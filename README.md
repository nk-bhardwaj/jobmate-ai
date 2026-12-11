# NorthLine

AI-powered job search and application assistant.

## Quick Start

### Backend (FastAPI + Celery + PostgreSQL)

```bash
cd backend
cp .env.example .env  # fill in DATABASE_URL, REDIS_URL, GROQ_API_KEY, etc.
uv sync --frozen --no-dev
psql "$DATABASE_URL" -f database/schema.sql
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 &
uv run celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=info &
uv run celery -A app.workers.celery_app:celery_app beat --loglevel=info
```

See [backend/README.md](backend/README.md) for details.

### Frontend (Next.js + TypeScript)

```bash
cd frontend
npm install
cp .env.example .env  # set NEXT_PUBLIC_API_URL, etc.
npm run dev
# Open http://localhost:3000
```

See [frontend/README.md](frontend/README.md) for details.

## Repo Structure

```
backend/   # FastAPI + Celery + PostgreSQL
frontend/  # Next.js + TypeScript + Tailwind
docs/      # Architecture, DB, API, Deployment, Environment docs
scripts/   # Operational scripts
.gitignore # Excludes .env, __pycache__, .next/
```

## Documentation

- [backend/README.md](backend/README.md) — Overview, features, tech stack, testing, linting
- [docs/architecture.md](docs/architecture.md) — System diagrams, data flows, reliability patterns
- [docs/database.md](docs/database.md) — Schema reference, migrations, table lifecycle
- [docs/api.md](docs/api.md) — Endpoint reference, schemas, error handling
- [docs/deployment.md](docs/deployment.md) — Render blueprint, start commands, env vars
- [docs/environment.md](docs/environment.md) — Required/optional env vars, key generation

## Tests & Lint

```bash
uv run pytest          # all 340 tests pass
uv run ruff check .    # clean
uv run ruff format .   # format
```