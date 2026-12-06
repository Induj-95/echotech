# AI Models & Token Optimization Strategy

Project Echo enforces strict token and cost discipline without removing or degrading any intelligence capability:

1. **Task-Complexity Model Routing**:
   - Extraction & discovery explanation tasks route to fast, low-cost extraction models (`gpt-4o-mini`, `claude-3-5-haiku-latest`, `gemini-2.5-flash`).
   - Complex cross-document synthesis & RAG reasoning route to stronger reasoning models (`gpt-4o`, `claude-sonnet-4-20250514`, `gemini-2.5-pro`).
   - Configurable `QUALITY_MODE` (`economy` | `balanced` | `high_accuracy`).
2. **Compact System Prompts & Structured JSON Schemas**:
   - Extraction uses a terse schema prompt (~55 tokens) returning strict JSON rather than verbose prose.
3. **Batch Document Processing**:
   - Multiple chunks are combined into ~3,600-character extraction batches instead of 1 LLM call per chunk.
4. **Content-Hash Embedding Deduplication & Caching**:
   - Unchanged chunks across document versions or re-uploads reuse stored `DocumentChunk.embedding` vectors and Redis/LRU embedding cache entries.
5. **LLM Response Caching**:
   - Deterministic cache keys (`provider + model + system_prompt + user_prompt`) cached in Redis or in-memory LRU (`ENABLE_LLM_CACHE=true`).
6. **Metadata-First + RBAC Filtering Before Ranking**:
   - SQL filters narrow the candidate chunk space before vector scoring.
7. **Context Compression**:
   - `compress_context()` removes duplicate sentences across overlapping chunks and trims strictly within `CONTEXT_MAX_TOKENS` while preserving citations.
8. **Token & Cost Telemetry**:
   - Every AI operation writes input tokens, output tokens, cache hit status, and estimated USD cost to `token_usage_logs`, surfaced on `/analytics`.
9. **Local Grounded Fallback (`echo-grounded-nlp-v1` + `local-semantic-proj-384`)**:
   - When external provider keys are omitted, Project Echo runs real extractive NLP, concept-clustered 384-d semantic projections, and deterministic synthesis locally with zero fabricated output.
