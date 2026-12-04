from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "JobMate AI"
    app_version: str = "0.1.0"
    debug: bool = False

    host: str = "0.0.0.0"
    port: int = 8000
    reload: bool = False

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/jobmate_ai"
    database_pool_size: int = 10
    database_max_overflow: int = 20

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    # Groq AI configuration (centralized AI module)
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = 30.0
    groq_max_retries: int = 2
    groq_retry_backoff_seconds: float = 1.0

    # Celery / Redis configuration. The connection URL is supplied through the
    # environment so credentials are never committed to source control.
    redis_url: str | None = None

    cors_origins: list[str] = ["http://localhost:3000"]

    # Supabase configuration
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_service_role_key: str | None = None

    # JWT authentication configuration
    jwt_secret_key: str = "your-jwt-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60


settings = Settings()
