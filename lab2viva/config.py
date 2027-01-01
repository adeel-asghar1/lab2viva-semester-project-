"""Application configuration loaded from environment variables."""

import os
from copy import deepcopy
from functools import lru_cache
from typing import Any

from dotenv import load_dotenv

load_dotenv()

DEFAULT_OPENROUTER_MODEL = "nvidia/nemotron-3.5-super-vl:free"
DEFAULT_CHUNK_SIZE = 900
DEFAULT_CHUNK_OVERLAP = 150
DEFAULT_TOP_K = 4
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 1000
# Practice-test generation returns 5-10 detailed MCQs (plus reasoning tokens
# on reasoning-capable free models). A live openrouter/free request routed to
# a reasoning-mandatory model that spent all 4000 tokens reasoning and returned
# no content. 8192 is the smallest max_completion_tokens among current free
# models, so it fits the whole free router pool without exceeding provider caps.
QUIZ_MAX_TOKENS = 8192
QUIZ_REQUEST_TIMEOUT_SECONDS = 120.0
# Study Planner topic extraction returns 5-15 topics as structured JSON.
# The 1000-token default was exhausted before the JSON completed.
PLANNER_MAX_TOKENS = 8192
PLANNER_REQUEST_TIMEOUT_SECONDS = 120.0
# OpenRouter-specific extra_body options keyed by exact model ID.
# Only explicitly listed models receive these parameters.
MODEL_SPECIFIC_EXTRA_BODY = {
    "particle-ai/particle-1:free": {
        "reasoning": {"effort": "none"},
    },
    "nvidia/nemotron-3-ultra-550b-a55b:free": {
        "reasoning": {"effort": "none"},
    },
}


def get_model_extra_body(model: str) -> dict[str, Any]:
    """Return a copy of model-specific OpenRouter extra_body options."""
    options = MODEL_SPECIFIC_EXTRA_BODY.get(model)
    return deepcopy(options) if options else {}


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
