"""Core configuration using Pydantic Settings."""
from functools import lru_cache
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "Financial Intelligence System"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = Field(default="dev-secret-key-change-in-production-32c")

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4

    OPENAI_API_KEY: str = "sk-placeholder"
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_MAX_TOKENS: int = 4096
    OPENAI_TEMPERATURE: float = 0.1

    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/financial_intel"
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    CHROMA_HOST: str = "localhost"
    CHROMA_PORT: int = 8001
    CHROMA_COLLECTION_NAME: str = "financial_documents"
    CHROMA_PERSIST_DIRECTORY: str = "./data/chroma_db"

    UPLOAD_DIR: str = "./data/uploads"
    PROCESSED_DIR: str = "./data/processed"
    REPORTS_DIR: str = "./data/reports"
    MAX_UPLOAD_SIZE_MB: int = 50
    SUPPORTED_FORMATS: str = "pdf,docx,xlsx,csv,txt"

    RAG_CHUNK_SIZE: int = 512
    RAG_CHUNK_OVERLAP: int = 64
    RAG_TOP_K: int = 5
    RAG_SIMILARITY_THRESHOLD: float = 0.75

    RISK_HIGH_THRESHOLD: float = 0.75
    RISK_MEDIUM_THRESHOLD: float = 0.45
    RISK_LOW_THRESHOLD: float = 0.20

    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:8080"
    LOG_LEVEL: str = "INFO"

    @property
    def allowed_origins_list(self):
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    @property
    def supported_formats_list(self):
        return [f.strip() for f in self.SUPPORTED_FORMATS.split(",")]

    @property
    def max_upload_size_bytes(self):
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"

@lru_cache()
def get_settings():
    return Settings()

settings = get_settings()
