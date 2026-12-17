"""Application settings and configuration."""

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="MEMORIA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Qdrant settings
    qdrant_path: Path = Field(
        default=Path.home() / ".mcp-memoria" / "qdrant",
        description="Path for Qdrant local storage",
    )
    qdrant_host: str | None = Field(
        default=None,
        description="Qdrant server host (if using server mode)",
    )
    qdrant_port: int = Field(
        default=6333,
        description="Qdrant server port",
    )

    # Ollama settings
    ollama_host: str = Field(
        default="http://localhost:11434",
        description="Ollama server URL",
    )
    embedding_model: str = Field(
        default="nomic-embed-text",
        description="Ollama model for embeddings",
    )
    embedding_dimensions: int = Field(
        default=768,
        description="Embedding vector dimensions",
    )
    llm_model: str = Field(
        default="llama3.2",
        description="Ollama model for LLM generation (used by reflect and observe tools)",
    )

    # Inference backend selection (per-capability).
    # "ollama" = local Ollama server (default, cross-platform).
    # "mlx"    = OpenAI-compatible local server (e.g. omlx / mlx_lm.server,
    #            Apple Silicon only). Configured via the mlx_* settings below.
    embedding_backend: Literal["ollama", "mlx"] = Field(
        default="ollama",
        description="Backend for embeddings: 'ollama' or 'mlx' (OpenAI-compatible)",
    )
    llm_backend: Literal["ollama", "mlx"] = Field(
        default="ollama",
        description="Backend for chat/LLM generation: 'ollama' or 'mlx'",
    )

    # MLX / OpenAI-compatible server settings (used when *_backend == 'mlx')
    mlx_host: str = Field(
        default="http://127.0.0.1:8000/v1",
        description="Base URL of the OpenAI-compatible server (must end with /v1)",
    )
    mlx_api_key: str = Field(
        default="",
        description="Bearer API key for the MLX/OpenAI-compatible server",
    )
    mlx_embedding_model: str = Field(
        default="multilingual-e5-base-mlx",
        description="Embedding model id on the MLX server",
    )
    mlx_embedding_dimensions: int = Field(
        default=768,
        description="Embedding dimensions for the MLX embedding model",
    )
    mlx_llm_model: str = Field(
        default="mlx-community--Llama-3.2-3B-Instruct-4bit",
        description="Chat model id on the MLX server (reflect/observe)",
    )

    # Cache settings
    cache_path: Path = Field(
        default=Path.home() / ".mcp-memoria" / "cache",
        description="Path for embedding cache",
    )
    cache_enabled: bool = Field(
        default=True,
        description="Enable embedding caching",
    )

    # Memory settings
    default_memory_type: Literal["episodic", "semantic", "procedural"] = Field(
        default="episodic",
        description="Default memory type for storage",
    )
    verified_procedures: dict[str, datetime] = Field(
        default_factory=dict,
        description="Trusted SHA-256(id + newline + procedure text) to review date. Only breaks ties.",
    )
    default_recall_limit: int = Field(
        default=5,
        description="Default number of results for recall",
    )
    min_similarity_score: float = Field(
        default=0.5,
        description="Minimum similarity score for recall",
    )

    # Consolidation settings
    consolidation_threshold: float = Field(
        default=0.9,
        description="Similarity threshold for memory consolidation",
    )
    forgetting_days: int = Field(
        default=30,
        description="Days before applying forgetting to unused memories",
    )
    min_importance_threshold: float = Field(
        default=0.3,
        description="Minimum importance to retain during forgetting",
    )

    # Chunking settings
    chunk_size: int = Field(
        default=500,
        description="Default chunk size for text splitting",
    )
    chunk_overlap: int = Field(
        default=50,
        description="Overlap between chunks",
    )

    # Update check
    skip_update_check: bool = Field(
        default=False,
        description="Skip checking for updates at startup",
    )

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="Logging level",
    )
    log_file: Path | None = Field(
        default=None,
        description="Log file path (if set, logs are written to file in addition to stderr)",
    )

    # HTTP transport settings
    http_port: int | None = Field(
        default=None,
        description="HTTP port for SSE transport (if set, uses HTTP instead of stdio)",
    )
    http_host: str = Field(
        default="0.0.0.0",
        description="HTTP host to bind to",
    )

    # PostgreSQL settings (optional, enables relational data features)
    database_url: str | None = Field(
        default=None,
        description="PostgreSQL connection URL (e.g., postgresql://user:pass@host:5432/db)",
    )
    db_migrate: bool = Field(
        default=True,
        description="Run database migrations on startup (safe: tracked and idempotent)",
    )
    db_pool_min: int = Field(
        default=2,
        description="Minimum database connection pool size",
    )
    db_pool_max: int = Field(
        default=10,
        description="Maximum database connection pool size",
    )

    # Work tracking settings
    work_max_parallel_sessions: int = Field(
        default=5,
        description="Maximum number of parallel active/paused work sessions (0 = unlimited)",
    )
    work_session_warning_hours: float = Field(
        default=8.0,
        description="Hours after which an open session triggers a forgotten-session warning",
    )

    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        self.qdrant_path.mkdir(parents=True, exist_ok=True)
        self.cache_path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
