from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Project Echo"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = True

    # Security
    secret_key: str = Field(
        default="dev-only-project-echo-secret-key-change-in-production-2026"
    )
    access_token_expire_minutes: int = 720
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database
    database_url: str = "sqlite:///./data/echo.db"

    # Redis
    redis_url: str = ""

    # Storage
    storage_backend: str = "local"
    local_storage_path: str = "./data/uploads"
    s3_bucket: str = ""
    s3_region: str = "us-east-1"
    s3_endpoint_url: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""

    # AI Providers
    ai_provider: str = "auto"  # auto | openai | anthropic | gemini | ollama | local
    embedding_provider: str = "auto"  # auto | openai | gemini | ollama | local

    openai_api_key: str = ""
    openai_extraction_model: str = "gpt-4o-mini"
    openai_reasoning_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"

    anthropic_api_key: str = ""
    anthropic_extraction_model: str = "claude-3-5-haiku-latest"
    anthropic_reasoning_model: str = "claude-sonnet-4-20250514"

    gemini_api_key: str = ""
    gemini_extraction_model: str = "gemini-2.5-flash"
    gemini_reasoning_model: str = "gemini-2.5-pro"
    gemini_embedding_model: str = "text-embedding-004"

    ollama_base_url: str = "http://localhost:11434"
    ollama_extraction_model: str = "llama3.2"
    ollama_reasoning_model: str = "qwen2.5:14b"
    ollama_embedding_model: str = "nomic-embed-text"

    # Token & Cost Optimization
    chunk_max_chars: int = 1200
    chunk_min_chars: int = 350
    chunk_overlap_chars: int = 180
    retrieval_top_k: int = 8
    context_max_tokens: int = 2800
    enable_llm_cache: bool = True
    enable_embedding_cache: bool = True
    enable_batch_extraction: bool = True
    quality_mode: str = "balanced"  # economy | balanced | high_accuracy

    embedding_dimension: int = 384

    # Escalation, Call & Manager Email Notifications
    default_manager_email: str = "krishna@godmail.1"
    notification_sla_minutes: int = 30
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "echo-alerts@trivora.io"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    default_escalation_phone: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def storage_dir(self) -> Path:
        path = Path(self.local_storage_path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def resolve_active_llm_provider(self) -> str:
        if self.ai_provider and self.ai_provider != "auto":
            return self.ai_provider
        if self.openai_api_key:
            return "openai"
        if self.anthropic_api_key:
            return "anthropic"
        if self.gemini_api_key:
            return "gemini"
        return "local"

    def resolve_active_embedding_provider(self) -> str:
        if self.embedding_provider and self.embedding_provider != "auto":
            return self.embedding_provider
        if self.openai_api_key:
            return "openai"
        if self.gemini_api_key:
            return "gemini"
        return "local"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    # Ensure local data directory exists for SQLite / uploads
    os.makedirs("./data", exist_ok=True)
    os.makedirs(settings.local_storage_path, exist_ok=True)
    return settings
