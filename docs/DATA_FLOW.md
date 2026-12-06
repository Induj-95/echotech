# Data Flow & Ingestion Pipeline

## 1. Ingestion & Memory Evolution Flow

1. **Upload / Text Ingestion**: Client submits files (`POST /api/v1/documents/upload`) or text/transcript (`POST /api/v1/documents/ingest-text`).
2. **Validation & Deduplication**:
   - Raw bytes are extracted per format (`pypdf` preserving page numbers, `python-docx` preserving headings/tables, CSV row formatting, Markdown/Transcript section detection).
   - `SHA-256` hash of normalized text is computed.
   - If the exact hash already exists, ingestion short-circuits (`duplicate_detected=true`).
   - If the same `title + project` has new content, `Document.current_version` increments and a new `DocumentVersion` row is saved while preserving all previous versions.
3. **Adaptive Chunking & Embedding Caching**:
   - Text is split along section/page boundaries into overlapping chunks (`CHUNK_MAX_CHARS=1200`, `CHUNK_OVERLAP_CHARS=180`).
   - Existing chunk `content_hash` values reuse stored embeddings without recomputing vectors.
4. **Batched Knowledge Extraction**:
   - Chunks are batched into compact prompts to extract summary, entities, decisions, problems, solutions, events, action items, and lessons learned.
5. **Memory Extension & Graph Linking**:
   - `MemoryService` checks similarity against existing memories in the same project/type and creates `MemoryRevision` updates when extending existing knowledge.
   - `KnowledgeGraphService` resolves canonical entity keys and inserts weighted edges with source document excerpts.
6. **Proactive Intelligence**:
   - `DiscoveryService` compares new memory items against historical memory from other projects/timeframes and surfaces high-confidence forgotten solutions.
   - `ConflictDetectionService` compares against same-project/same-category records for contradictory directives, quantitative discrepancies, or superseded decisions.

## 2. Query & Grounded Retrieval Flow

1. User submits a question + optional filters (`project`, `team`, `person`, `source_type`, `category`, `date_from`, `date_to`).
2. `AuthenticationService` resolves `accessible_doc_ids` for the authenticated user's role, teams, and projects **before** vector or keyword search runs.
3. `RetrievalService` executes hybrid retrieval (`0.58 * semantic + 0.34 * keyword + 0.08 * recency`).
4. Anti-hallucination gate checks minimum hybrid score and grounding; if insufficient, returns an explicit refusal without citations.
5. `compress_context()` deduplicates sentences and caps prompt size within `CONTEXT_MAX_TOKENS`.
6. Answer streams over SSE (`meta` -> `token` -> `done`) with clickable citations (`document_id`, `page_number`, `section_title`, `quote`).
