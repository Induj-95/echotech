# PROJECT ECHO — Organizational Memory System (TRIVORA 2026)

Project Echo transforms scattered organizational documents, meeting transcripts, postmortems, architecture decision records, and project updates into a continuously evolving, searchable, cross-project organizational memory.

## Key Capabilities

1. **Multi-Format Knowledge Ingestion** (`PDF`, `DOCX`, `TXT`, `CSV`, `Markdown`, Meeting Transcripts, Direct Text)
   - Adaptive section-aware chunking with contextual overlap, SHA-256 duplicate detection, and full document version history.
   - Structured extraction of decisions, problems, solutions, events, action items, lessons learned, and entities.
2. **Intelligent Hybrid Knowledge Retrieval**
   - Combines semantic vector search (`pgvector` on PostgreSQL / normalized dense cosine search on SQLite), keyword BM25-style ranking, and metadata + RBAC filtering.
   - Streaming conversational RAG (`SSE`) with inline citations, clickable source page/section references, contextual follow-up questions, and an anti-hallucination gate when evidence is insufficient.
3. **Forgotten Knowledge Discovery (Signature Feature)**
   - Proactively scans historical organizational memory when new documents/problems arrive.
   - Multi-factor relevance scoring: **Semantic Similarity + Entity/Concept Overlap + Problem-to-Solution Context Pairing + Temporal Recency**.
   - Explains *why* historical knowledge from an unrelated project or team matters right now and cites the original source.
4. **Persistent Organizational Memory & Knowledge Graph**
   - Extends existing memory records with revisions rather than isolating facts.
   - Interactive entity-relationship graph connecting Employees, Teams, Projects, Documents, Decisions, Events, Problems, Solutions, and Technologies.
5. **Conflict & Outdated Knowledge Monitor**
   - Detects contradictory decisions, quantitative policy mismatches (e.g. `30 days` vs `180 days`), opposite directives, and superseded solutions without silently overwriting history.
6. **Decision Intelligence**
   - Chronological decision timeline showing what was decided, by whom, why, alternatives considered, supporting evidence, and supersession chains.
7. **Real Database Analytics & Token Cost Telemetry**
   - Live metrics computed directly from SQL tables plus AI token/cost/cache tracking.
8. **Security & RBAC**
   - JWT authentication, PBKDF2-HMAC-SHA256 passwords, `admin` / `member` roles, and strict project/team-level retrieval isolation.

## Quick Start (Local Development)

### 1. Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- Health check: `http://localhost:8000/api/v1/health`
- Interactive API docs (Swagger): `http://localhost:8000/docs`
- On first startup, the backend initializes the database and seeds the clearly labeled **TRIVORA 2026 `[DEMO]`** dataset.

### 2. Frontend (Next.js)

```powershell
cd frontend
npm run dev
```

Open `http://localhost:3000`.

### Demonstration Accounts (`[DEMO]`)

| Role | Email | Password | Access Scope |
|---|---|---|---|
| Admin | `krishna@godmail.1` | `EchoAdmin2026!` | All teams & projects (including restricted `Project Titan` & `Cloud Computing`) |
| Member | `induj@gmail.com` | `EchoUser2026!` | `Cloud Computing`, `Platform Infra`, `Core Data` |
| Member | `maya.lin@trivora.io` | `EchoUser2026!` | `Core Data`, `Payments` (`Atlas`, `Helios`, `Orion`, `Cloud Computing`) |
| Member | `raj.patel@trivora.io` | `EchoUser2026!` | `Platform Infra`, `Cloud Computing` |

### Demonstration Signature Scenario

1. Sign in and open **Forgotten Knowledge** (`/discoveries`).
2. Inspect the discovery linking **Project Orion** (*Checkout API Latency & Database Timeout Escalation*) to **Project Atlas**'s 6-month-old postmortem (*HikariCP & PostgreSQL Connection Pool Postmortem*).
3. Project Echo surfaces the forgotten **PgBouncer transaction pooling + keyset cursor pagination** solution, explains why it matters to Project Orion, and links directly to the original source.

## Configuring External AI Providers

Copy `.env.example` to `.env` in the repository root and set any of:
- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `GEMINI_API_KEY`
- Or run local Ollama (`AI_PROVIDER=ollama`)

When no external API key is configured, `AI_PROVIDER=auto` uses Project Echo's local deterministic grounded NLP and semantic projection engine (`local-semantic-proj-384`), ensuring every workflow remains 100% functional without fabricating answers or citations.

## Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Data Flow & Ingestion Pipeline](docs/DATA_FLOW.md)
- [AI Models & Token Optimization](docs/AI_MODELS_AND_TOKEN_OPTIMIZATION.md)
- [API Reference](docs/API.md)
- [Cloud Deployment Guide](docs/DEPLOYMENT.md)

## Third-Party Libraries, APIs & AI Output Evaluation

- **Backend & Storage**: FastAPI, SQLAlchemy, Alembic, PostgreSQL + `pgvector` (SQLite fallback in local dev), Redis, `pypdf`, `python-docx`, `numpy`, `PyJWT`, `httpx`.
- **Frontend**: Next.js 15, React 19, TypeScript, Tailwind CSS, Lucide Icons, Recharts.
- **AI Providers & Evaluation**: Optional OpenAI, Anthropic, Google Gemini, or Ollama APIs, paired with our local 384-d semantic projection (`local-semantic-proj-384`) and deterministic grounded synthesis (`echo-grounded-nlp-v1`). Every AI response reports a live `groundedness_score` (evidence-token claim coverage), `confidence`, and refuses unsupported queries (`insufficient_evidence=true`).
- **Notifications**: Optional SMTP (`smtplib`) and Twilio Voice REST API integrations with persistent `EscalationDispatchLog` fallback.
