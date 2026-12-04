
from fastapi import FastAPI

app = FastAPI(
    title="JobMate AI",
    description="AI-powered job search and application assistant",
    version="0.1.0",
)


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": "jobmate-ai",
    }
