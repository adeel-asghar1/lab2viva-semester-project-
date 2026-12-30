"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

DEFAULT_OPENROUTER_MODEL = "nvidia/nemotron-3.5-super-vl:free"
DEFAULT_CHUNK_SIZE = 900
DEFAULT_CHUNK_OVERLAP = 150
DEFAULT_TOP_K = 4
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 1000


@lru_cache()
def get_settings() -> dict:
    """Return cached application settings."""
    model = os.getenv("OPENROUTER_MODEL", "") or DEFAULT_OPENROUTER_MODEL
    return {
        "openrouter_api_key": os.getenv("OPENROUTER_API_KEY", ""),
        "openrouter_model": model,
        "openrouter_base_url": os.getenv(
            "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
        ),
    }


def get_rag_settings() -> dict:
    """Return RAG-specific settings."""
    return {
        "chunk_size": int(os.getenv("CHUNK_SIZE", str(DEFAULT_CHUNK_SIZE))),
        "chunk_overlap": int(os.getenv("CHUNK_OVERLAP", str(DEFAULT_CHUNK_OVERLAP))),
        "top_k": int(os.getenv("TOP_K", str(DEFAULT_TOP_K))),
    }
