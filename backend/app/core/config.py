import os
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NexLead AI — Sales Intelligence & Automation Platform"
    APP_ENV: str = "development"
    DEBUG: bool = False

    # Database: PostgreSQL via DATABASE_URL, or SQLite fallback for zero-friction local dev
    DATABASE_URL: str = "sqlite:///./sales_pro.db"

    # Redis / Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # Auth & Encryption
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-change-in-production-9f8a7b6c5d4e"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    ENCRYPTION_KEY: str = ""

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"

    # Groq LLM
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    # RAG / Embeddings
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    RAG_CHUNK_SIZE: int = 600
    RAG_CHUNK_OVERLAP: int = 100
    RAG_TOP_K: int = 4

    # Limits & Storage
    MAX_UPLOAD_SIZE_MB: int = 10
    RATE_LIMIT_DEFAULT: str = "120/minute"
    DATA_DIR: str = "/tmp/data" if os.getenv("VERCEL") == "1" else "data"

    # Optional external integrations
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def vector_store_dir(self) -> str:
        path = os.path.join(self.DATA_DIR, "vector_store")
        os.makedirs(path, exist_ok=True)
        return path

    @property
    def ml_models_dir(self) -> str:
        path = os.path.join(self.DATA_DIR, "models")
        os.makedirs(path, exist_ok=True)
        return path

    @property
    def uploads_dir(self) -> str:
        path = os.path.join(self.DATA_DIR, "uploads")
        os.makedirs(path, exist_ok=True)
        return path


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
