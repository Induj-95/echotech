from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.cache import get_cache, stable_cache_key
from app.core.config import get_settings
from app.core.runtime_config import get_runtime_ai_config
from app.models.audit import TokenUsageLog


MODEL_PRICING_PER_1K: Dict[str, Tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o": (0.00250, 0.01000),
    "claude-3-5-haiku-latest": (0.00080, 0.00400),
    "claude-sonnet-4-20250514": (0.00300, 0.01500),
    "gemini-2.5-flash": (0.00015, 0.00060),
    "gemini-2.5-pro": (0.00125, 0.00500),
}


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def compress_context(chunks: List[Dict[str, Any]], max_tokens: int) -> List[Dict[str, Any]]:
    """Deduplicate near-identical sentences and fit retrieved evidence within token budget."""
    seen_sentences = set()
    kept: List[Dict[str, Any]] = []
    used_tokens = 0

    for ch in chunks:
        lines = [ln.strip() for ln in re.split(r"(?<=[.!?])\s+|\n+", ch["content"]) if ln.strip()]
        unique_lines: List[str] = []
        for ln in lines:
            norm = re.sub(r"\s+", " ", ln.lower())
            if norm not in seen_sentences:
                seen_sentences.add(norm)
                unique_lines.append(ln)
        compressed_text = " ".join(unique_lines) if unique_lines else ch["content"]
        tok = estimate_tokens(compressed_text)
        if used_tokens + tok > max_tokens and kept:
            remaining_chars = max(180, (max_tokens - used_tokens) * 4)
            if remaining_chars > 200:
                copy = dict(ch)
                copy["content"] = compressed_text[:remaining_chars].rstrip() + "..."
                kept.append(copy)
            break
        copy = dict(ch)
        copy["content"] = compressed_text
        kept.append(copy)
        used_tokens += tok
    return kept


class LLMProviderService:
    """Unified, token-optimized LLM abstraction supporting OpenAI, Anthropic, Gemini, Ollama, and Local Grounded NLP."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.cache = get_cache()

    def resolve_model(self, task_complexity: str = "extraction", db: Optional[Session] = None) -> Tuple[str, str]:
        rt = get_runtime_ai_config(db)
        provider = rt.ai_provider
        quality = rt.quality_mode
        use_reasoning = task_complexity == "reasoning" and quality != "economy"

        if provider == "openai":
            model = rt.reasoning_model if use_reasoning else rt.extraction_model
            return "openai", model or (self.settings.openai_reasoning_model if use_reasoning else self.settings.openai_extraction_model)
        if provider == "anthropic":
            model = self.settings.anthropic_reasoning_model if use_reasoning else self.settings.anthropic_extraction_model
            return "anthropic", model
        if provider == "gemini":
            model = self.settings.gemini_reasoning_model if use_reasoning else self.settings.gemini_extraction_model
            return "gemini", model
        if provider == "ollama":
            model = self.settings.ollama_reasoning_model if use_reasoning else self.settings.ollama_extraction_model
            return "ollama", model
        return "local", "echo-grounded-nlp-v1"

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        operation: str,
        task_complexity: str = "extraction",
        db: Optional[Session] = None,
        document_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        rt = get_runtime_ai_config(db)
        provider, model = self.resolve_model(task_complexity, db=db)
        if provider == "local":
            return None

        cache_key = stable_cache_key("llm_json", provider, model, system_prompt, user_prompt)
        if rt.enable_llm_cache:
            cached = self.cache.get_json(cache_key)
            if cached is not None:
                self._log_usage(db, operation, provider, model, 0, 0, True, document_id)
                return cached

        text_out, in_tok, out_tok = self._call_remote(
            provider=provider,
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            json_mode=True,
        )
        if not text_out:
            return None

        parsed = self._parse_json_safe(text_out)
        if parsed is not None:
            if rt.enable_llm_cache:
                self.cache.set_json(cache_key, parsed, ttl_seconds=86400)
            self._log_usage(db, operation, provider, model, in_tok, out_tok, False, document_id)
        return parsed

    def complete_text(
        self,
        system_prompt: str,
        user_prompt: str,
        operation: str,
        task_complexity: str = "reasoning",
        db: Optional[Session] = None,
        document_id: Optional[str] = None,
    ) -> Optional[str]:
        rt = get_runtime_ai_config(db)
        provider, model = self.resolve_model(task_complexity, db=db)
        if provider == "local":
            return None

        cache_key = stable_cache_key("llm_text", provider, model, system_prompt, user_prompt)
        if rt.enable_llm_cache:
            cached = self.cache.get_json(cache_key)
            if isinstance(cached, dict) and "text" in cached:
                self._log_usage(db, operation, provider, model, 0, 0, True, document_id)
                return cached["text"]

        text_out, in_tok, out_tok = self._call_remote(
            provider=provider,
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            json_mode=False,
        )
        if text_out:
            if rt.enable_llm_cache:
                self.cache.set_json(cache_key, {"text": text_out}, ttl_seconds=43200)
            self._log_usage(db, operation, provider, model, in_tok, out_tok, False, document_id)
        return text_out

    def _call_remote(
        self,
        provider: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = False,
    ) -> Tuple[Optional[str], int, int]:
        in_est = estimate_tokens(system_prompt + user_prompt)
        try:
            if provider == "openai" and self.settings.openai_api_key:
                from openai import OpenAI

                client = OpenAI(api_key=self.settings.openai_api_key)
                kwargs: Dict[str, Any] = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.1,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                resp = client.chat.completions.create(**kwargs)
                content = resp.choices[0].message.content or ""
                usage = resp.usage
                return (
                    content,
                    getattr(usage, "prompt_tokens", in_est),
                    getattr(usage, "completion_tokens", estimate_tokens(content)),
                )

            if provider == "anthropic" and self.settings.anthropic_api_key:
                from anthropic import Anthropic

                client = Anthropic(api_key=self.settings.anthropic_api_key)
                resp = client.messages.create(
                    model=model,
                    max_tokens=1400,
                    temperature=0.1,
                    system=system_prompt,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                content = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
                return (
                    content,
                    getattr(resp.usage, "input_tokens", in_est),
                    getattr(resp.usage, "output_tokens", estimate_tokens(content)),
                )

            if provider == "gemini" and self.settings.gemini_api_key:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.settings.gemini_api_key}"
                body: Dict[str, Any] = {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.1},
                }
                if json_mode:
                    body["generationConfig"]["responseMimeType"] = "application/json"
                r = httpx.post(url, json=body, timeout=35.0)
                r.raise_for_status()
                data = r.json()
                content = data["candidates"][0]["content"]["parts"][0]["text"]
                meta = data.get("usageMetadata", {})
                return (
                    content,
                    meta.get("promptTokenCount", in_est),
                    meta.get("candidatesTokenCount", estimate_tokens(content)),
                )

            if provider == "ollama":
                r = httpx.post(
                    f"{self.settings.ollama_base_url}/api/chat",
                    json={
                        "model": model,
                        "stream": False,
                        "format": "json" if json_mode else None,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                    timeout=45.0,
                )
                r.raise_for_status()
                content = r.json()["message"]["content"]
                return content, in_est, estimate_tokens(content)
        except Exception:
            return None, 0, 0
        return None, 0, 0

    @staticmethod
    def _parse_json_safe(raw: str) -> Optional[Dict[str, Any]]:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
        try:
            obj = json.loads(cleaned)
            return obj if isinstance(obj, dict) else {"items": obj}
        except Exception:
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except Exception:
                    return None
        return None

    @staticmethod
    def _log_usage(
        db: Optional[Session],
        operation: str,
        provider: str,
        model: str,
        in_tok: int,
        out_tok: int,
        cache_hit: bool,
        document_id: Optional[str],
    ) -> None:
        if db is None:
            return
        in_rate, out_rate = MODEL_PRICING_PER_1K.get(model, (0.0, 0.0))
        cost = (in_tok / 1000.0) * in_rate + (out_tok / 1000.0) * out_rate
        db.add(
            TokenUsageLog(
                operation=operation,
                provider=provider,
                model=model,
                input_tokens=in_tok,
                output_tokens=out_tok,
                estimated_cost_usd=round(cost, 6),
                cache_hit=cache_hit,
                document_id=document_id,
            )
        )
        db.commit()
