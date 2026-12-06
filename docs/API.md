# API Reference (`/api/v1`)

Interactive OpenAPI/Swagger documentation is served at `/docs` when the backend is running.

## Health & Demo
- `GET /api/v1/health` — Database, Redis/cache, and active AI provider status.
- `POST /api/v1/demo/seed` — (Admin) Idempotently seeds the TRIVORA 2026 `[DEMO]` dataset.

## Authentication & RBAC
- `POST /api/v1/auth/login` — Returns Bearer JWT and user profile.
- `POST /api/v1/auth/register` — Registers a standard member user.
- `GET /api/v1/auth/me` — Current user profile.
- `GET /api/v1/auth/users` — (Admin) List all users.
- `PATCH /api/v1/auth/users/{user_id}` — (Admin) Update role, teams, projects, active state.

## Knowledge Vault (Documents)
- `GET /api/v1/documents` — Paginated, RBAC-filtered document list (`project`, `team`, `source_type`, `status`, `search`).
- `POST /api/v1/documents/upload` — Multipart bulk upload (`PDF`, `DOCX`, `TXT`, `CSV`, `MD`).
- `POST /api/v1/documents/ingest-text` — Direct text / meeting transcript ingestion with versioning & duplicate detection.
- `GET /api/v1/documents/{document_id}` — Document details, version history, chunks, and extracted memory units.
- `POST /api/v1/documents/{document_id}/retry` — Idempotent retry for failed ingestion.
- `DELETE /api/v1/documents/{document_id}` — Delete document (admin or owner).

## Intelligent Retrieval & Assistant
- `POST /api/v1/search/query` — Hybrid search returning ranked chunks + metadata.
- `POST /api/v1/search/ask` — Grounded conversational RAG response with citations & follow-ups.
- `POST /api/v1/search/ask/stream` — Server-Sent Events (`meta`, `token`, `done`) streaming RAG endpoint.
- `GET /api/v1/search/sessions` & `GET /api/v1/search/sessions/{session_id}` — Persistent conversation threads.

## Memory, Graph, Discoveries, Conflicts, Decisions, Analytics, Settings
- `GET /api/v1/memory` — Persistent organizational memory units + revision history.
- `GET /api/v1/graph` — Subgraph query (`search`, `node_type`, `center_node_id`).
- `GET /api/v1/discoveries`, `POST /api/v1/discoveries/scan`, `PATCH /api/v1/discoveries/{id}`
- `GET /api/v1/conflicts`, `PATCH /api/v1/conflicts/{id}`
- `GET /api/v1/decisions`, `GET /api/v1/decisions/{id}`
- `GET /api/v1/analytics/overview`
- `GET /api/v1/settings`, `PUT /api/v1/settings`
