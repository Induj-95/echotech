# Cloud Deployment & Scalability Guide

## 1. Docker Compose (Full Production Stack Locally or on a VM)

```bash
cp .env.example .env
# Edit .env with strong SECRET_KEY and optional AI provider keys
docker compose up --build -d
```

This launches:
- **PostgreSQL 16 + pgvector** (`pgvector/pgvector:pg16`)
- **Redis 7** (`redis:7-alpine`) for distributed LLM/embedding caching
- **FastAPI Backend** (runs `alembic upgrade head` automatically on startup)
- **Next.js Frontend** (standalone production Node server)

## 2. One-Click Cloud Deployment Options

### Option A: Render Blueprint (`deploy/render.yaml`)
1. Push repository to GitHub/GitLab.
2. In Render Dashboard -> **New Blueprint Instance**, select `deploy/render.yaml`.
3. Render provisions managed PostgreSQL (`project-echo-db`), deploys `project-echo-backend` (Docker), and deploys `project-echo-frontend` (Docker) with `/api/v1/health` checks.

### Option B: Fly.io (`deploy/fly.toml`)
```bash
cd backend
fly launch --config ../deploy/fly.toml --copy-config
fly secrets set SECRET_KEY="$(openssl rand -hex 32)" DATABASE_URL="postgresql+psycopg://..."
fly deploy
```

### Option C: Google Cloud Run (`deploy/cloudrun/service.yaml`)
Build and push the backend image (`backend/Dockerfile`), store secrets in Secret Manager (`project-echo-secrets`), and apply `deploy/cloudrun/service.yaml`.

## 3. Storage & Scalability Considerations

- **Object Storage**: Switch `STORAGE_BACKEND=s3` and configure `S3_BUCKET`, `S3_REGION`, and `S3_ENDPOINT_URL` (AWS S3, Cloudflare R2, or GCS S3-interop) to decouple uploaded files from container disks.
- **Vector Indexing**: On PostgreSQL + pgvector, add an HNSW index (`CREATE INDEX idx_chunks_emb_hnsw ON document_chunks USING hnsw (embedding vector_cosine_ops);`) once chunk count exceeds ~50k rows.
- **Cost Control**: Enable Redis (`REDIS_URL`) so multiple backend workers share embedding and LLM response caches.
