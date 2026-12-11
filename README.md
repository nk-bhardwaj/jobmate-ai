# Northline

AI-powered job discovery and application management platform. Northline analyzes resumes, discovers relevant job opportunities, matches candidates with jobs, and helps track applications.

## Features

- **Resume Management:** Upload and manage resumes in PDF and DOCX formats.
- **AI Resume Parsing:** Extract skills, experience, education, and other relevant details.
- **Job Discovery:** Find relevant opportunities using AI-generated search queries.
- **Job Matching:** Generate relevance scores and skill-based matching evidence.
- **Gmail Integration:** Connect Gmail to find and extract job opportunities from job alert emails.
- **Application Tracking:** Track applications across Saved, Applied, Interview, Rejected, and Offer statuses.
- **Background Processing:** Handle resume parsing and job discovery asynchronously.

## Tech Stack

| Component | Technologies |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind CSS |
| Backend | FastAPI, Python |
| Database | Supabase PostgreSQL, pgvector |
| Storage | Supabase Storage |
| AI | Groq |
| Background Tasks | Celery, Redis |
| Authentication | JWT, Argon2id |
| Deployment | Vercel, Render |

## Project Structure

```text
northline/
├── backend/       # FastAPI application and Celery workers
├── frontend/      # Next.js application
├── docs/          # Technical and deployment documentation
├── scripts/       # Utility and operational scripts
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.13+
- Node.js and npm
- Supabase project
- Redis instance
- Groq API key

### Backend Setup

```bash
cd backend
cp .env.example .env
```

Configure the required environment variables in `.env`, including database, Redis, Supabase, and Groq credentials.

Install dependencies:

```bash
uv sync
```

Apply database migrations to your Supabase database before starting the application.

Start the API:

```bash
uv run uvicorn app.main:app --reload
```

Start the Celery worker in a separate terminal:

```bash
uv run celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=info
```

Start Celery Beat in another terminal:

```bash
uv run celery -A app.workers.celery_app:celery_app beat --loglevel=info
```

Backend API documentation:

[http://localhost:8000/docs](http://localhost:8000/docs)

For detailed instructions, see [backend/README.md](backend/README.md).

### Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env.local
```

Set `NEXT_PUBLIC_API_URL` in `.env.local` to your backend URL.

Start the development server:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

For detailed instructions, see [frontend/README.md](frontend/README.md).

## Documentation

- [Backend Documentation](backend/README.md)
- [Architecture](docs/architecture.md)
- [Database](docs/database.md)
- [API Reference](docs/api.md)
- [Deployment](docs/deployment.md)
- [Environment Variables](docs/environment.md)

## Testing and Code Quality

Run backend tests:

```bash
cd backend
uv run pytest
```

Run Ruff checks:

```bash
uv run ruff check .
```

Format Python code:

```bash
uv run ruff format .
```
## Deployment

- **Frontend:** [https://northline-amber.vercel.app](https://northline-amber.vercel.app)
- **Backend API:** [https://northline-prcx.onrender.com](https://northline-prcx.onrender.com)
- **API Documentation:** [https://northline-prcx.onrender.com/docs](https://northline-prcx.onrender.com/docs)
- **Background Worker:** [https://northline-worker.onrender.com](https://northline-worker.onrender.com)
- **Source Code:** [GitHub Repository](https://github.com/nk-bhardwaj/northline)

## License

No license has been specified yet.