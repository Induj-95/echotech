# Architecture — Project Echo

## System Topology

```mermaid
flowchart LR
    UI["Next.js 15 TypeScript UI"] -->|"REST + SSE + JWT"| API["FastAPI Backend (/api/v1)"]
    API --> AUTH["AuthenticationService (PBKDF2 + JWT + RBAC)"]
    API --> ING["DocumentIngestionService"]
    API --> RET["RetrievalService (Hybrid RAG)"]
    API --> ANA["AnalyticsService"]

    ING --> EXT["ExtractionService"]
    ING --> EMB["EmbeddingService"]
    ING --> MEM["MemoryService"]
    ING --> KG["KnowledgeGraphService"]
    ING --> DISC["DiscoveryService"]
    ING --> CONF["ConflictDetectionService"]
    ING --> DEC["DecisionIntelligenceService"]

    EMB --> LLM["LLMProviderService"]
    EXT --> LLM
    RET --> LLM
    DISC --> LLM

    API --> DB["PostgreSQL + pgvector / SQLite"]
    API --> CACHE["Redis / In-Memory LRU Cache"]
    ING --> STORE["StorageBackend (Local / S3-Compatible)"]
```

## Modular Backend Services

| Service | Responsibility |
|---|---|
| `AuthenticationService` | User creation, PBKDF2-HMAC-SHA256 verification, JWT issuance, RBAC, and cross-project document access filtering |
| `DocumentIngestionService` | Multi-format extraction (PDF, DOCX, TXT, CSV, MD), SHA-256 deduplication, version history, adaptive chunking, idempotent pipeline |
| `ExtractionService` | Batched structured JSON extraction of summaries, tags, entities, decisions, problems, solutions, events, action items |
| `EmbeddingService` | Provider-agnostic batched embeddings (OpenAI, Gemini, Ollama, or local 384-d semantic projection) with content-hash caching |
| `RetrievalService` | Metadata-first + RBAC filtering, pgvector/cosine semantic search, BM25-style keyword scoring, context compression, SSE streaming, refusal gate |
| `MemoryService` | Persistent memory units with similarity-based incremental memory extension and `MemoryRevision` history |
| `KnowledgeGraphService` | Canonical entity resolution and typed relationship edges (`SOLVED_BY`, `USES_TECH`, `AFFECTS`, `BELONGS_TO`, `WORKS_ON`) |
| `DiscoveryService` | Proactive cross-project Forgotten Knowledge engine combining semantic, entity overlap, context pairing, and recency scores |
| `ConflictDetectionService` | Cross-document detection of supersession, opposite polarity directives, quantitative mismatches, and mutually exclusive tech decisions |
| `DecisionIntelligenceService` | Chronological decision tracking with rationale, alternatives, evidence, and automatic supersession linking |
| `AnalyticsService` | Live SQL aggregation of knowledge coverage, entity connectivity, recurring problems, knowledge gaps, and AI token cost |
| `LLMProviderService` | Task-complexity model routing, structured JSON parsing, response caching, and `TokenUsageLog` accounting |
