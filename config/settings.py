"""
Configuration management using Pydantic Settings.
Loads settings from environment variables and .env file.
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # LLM API (using Google Gemini - free tier available)
    GEMINI_API_KEY: str

    # Redis Configuration
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # Database Configuration (SQLite for simplicity)
    DATABASE_URL: str = "sqlite:///./rag_engine.db"

    # Vector Database
    VECTOR_DB_PATH: str = "./chroma_db"

    # Embedding Model
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
