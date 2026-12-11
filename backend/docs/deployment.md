# Deployment

This section documents how to deploy NorthLine to production. The stack is a
FastAPI web service + Celery workers (with beat scheduler) + PostgreSQL +
Redis. The reference deployment uses Render; the same commands work on any
platform that runs a Docker/Python process.

## Services Overview

Three processes run the backend; all share the same codebase and env vars:

| Process | Command | Purpose |
|---------|---------|---------|
| Web API | `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT` | FastAPI server |
| Worker | `uv run celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=info` | Background tasks |
| Beat | `uv run celery -A app.workers.celery_app:celery_app beat --loglevel=info` | Recovery sweeps |

## Render Deployment

### 1. Create the services

In the Render dashboard, create **three** services from this repository, all
using the backend directory as the root:

- **Web Service** (`northline-backend`)
- **Background Worker** (`northline-worker`)
- **Background Worker (beat only)** — or use a single `render.yaml` to define
  all three via blueprint.

`render.yaml` is auto-detected if present. Minimal blueprint:

```yaml
services:
  - type: web
    name: northline-backend
    env: python
    rootDir: backend
    buildCommand: pip install uv && uv sync --frozen --no-dev
    startCommand: uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT
    healthCheckPath: /health
  - type: worker
    name: northline-worker
    env: python
    rootDir: backend
    buildCommand: pip install uv && uv sync --frozen --no-dev
    startCommand: uv run celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=info
  - type: worker
    name: northline-beat
    env: python
    rootDir: backend
    buildCommand: pip install uv && uv sync --frozen --no-dev
    startCommand: uv run celery -A app.workers.celery_app:celery_app beat --loglevel=info
```

### 2. Build

The build command installs `uv` and syncs dependencies from `uv.lock`:

```bash
pip install uv && uv sync --frozen --no-dev
```

This must be run from the `backend/` directory. `uv.lock` is committed and
sufficient for reproducible installs.

### 3. Start commands (exact)

- **Web**: `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Worker**: `uv run celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=info`
- **Beat**: `uv run celery -A app.workers.celery_app:celery_app beat --loglevel=info`

Alternatively, a single combined Web Service can run web + worker + beat with
`wait -n` to propagate first-exit termination:

```bash
uv run celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=info & \
uv run celery -A app.workers.celery_app:celery_app beat --loglevel=info & \
exec uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

## Required Environment Variables

Set these on every service (see [environment.md](environment.md) for the full
list):

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | PostgreSQL connection (Supabase/Neon) |
| `REDIS_URL` | Redis broker + results |
| `GROQ_API_KEY` | Groq LLM access |
| `JWT_SECRET_KEY` | JWT signing key (generate with `openssl rand -hex 32`) |
| `TOKEN_ENCRYPTION_KEY` | Fernet key for Gmail refresh tokens |
| `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET` | Google OAuth client |
| `GMAIL_REDIRECT_URI` | `https://<your-render-service>.onrender.com/api/v1/gmail/callback` |
| `CORS_ORIGINS` | `["https://<your-frontend-domain.com>"]` |
| `APP_NAME`, `APP_VERSION` | `NorthLine`, `1.0.0` |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | Storage |

## Database Setup (one-time)

Apply the schema to your PostgreSQL instance **before** deploying:

```bash
psql "$DATABASE_URL" -f database/schema.sql
# or migrate incrementally:
for f in database/migrations/*.sql; do psql "$DATABASE_URL" -f "$f"; done
```

The application also enables `pgvector` at startup
(`CREATE EXTENSION IF NOT EXISTS vector`), but the extension must be available
on the PostgreSQL instance (Supabase/Neon ships with it).

## Frontend (optional)

Deploy the frontend separately (e.g. Vercel from the `frontend/` directory).
Set the backend API URL in the frontend's `.env`/config to your Render web
service URL. Set `CORS_ORIGINS` on the backend to the frontend's origin.

## Health Check

The web service exposes `GET /health` (liveness) and `GET /health/db`
(readiness: runs `SELECT 1` + checks pgvector). Point Render's health check
path to `/health`.

## Notes

- Worker and beat processes initialize their own DB pool via Celery signals
  (`worker_init`/`worker_shutdown`); no special flags needed.
- `uv.lock` is committed; `uv sync --frozen --no-dev` is deterministic.
- Do not commit `.env` files; supply all secrets via environment variables.
- `GMAIL_REDIRECT_URI` must match the URI registered in Google Cloud Console
  for the OAuth client.