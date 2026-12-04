from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings can be overridden with environment variables (see .env.example)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    llm_provider: str = "anthropic"  # anthropic | ollama | fake
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-haiku-5-5"
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3.2"

    # Embeddings
    embedding_provider: str = "fastembed"  # fastembed | hash
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_cache_dir: str = "/models"

    # Vector store
    qdrant_url: str = ":memory:"  # e.g. http://qdrant:6333 in Docker
    collection_name: str = "documents"

    # RAG
    chunk_size: int = 800
    chunk_overlap: int = 150
    top_k: int = 4
    max_rewrites: int = 1

    # API
    api_key: str | None = None  # if set, every request needs the X-API-Key header
    max_upload_mb: int = 10
    ingest_sample_on_startup: bool = True
    sample_dir: str = "data/sample"


@lru_cache
def get_settings() -> Settings:
    return Settings()
