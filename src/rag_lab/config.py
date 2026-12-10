"""Configuration and provider resolution for the RAG Answer Quality Lab."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
EVAL_DATASET_PATH = PROJECT_ROOT / "data" / "eval_dataset.json"
CACHE_DIR = PROJECT_ROOT / ".cache"
RESULTS_DIR = PROJECT_ROOT / "results"


@dataclass(frozen=True)
class ProviderConfig:
    """Resolved runtime configuration for LLM generation, judging, and embeddings."""

    provider: str  # "openai" | "gemini" | "anthropic" | "offline"
    embed_provider: str  # "openai" | "gemini" | "tfidf"
    openai_api_key: str | None = None
    openai_chat_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"
    gemini_api_key: str | None = None
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embed_model: str = "gemini-embedding-001"
    anthropic_api_key: str | None = None
    anthropic_chat_model: str = "claude-3-5-haiku-latest"


def load_config(provider_override: str | None = None, env_path: Path | None = None) -> ProviderConfig:
    """Load environment configuration and auto-select an active LLM provider."""
    load_dotenv(dotenv_path=env_path or (PROJECT_ROOT / ".env"), override=False)

    openai_key = os.getenv("OPENAI_API_KEY") or None
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None
    anthropic_key = os.getenv("ANTHROPIC_API_KEY") or None

    requested = (provider_override or os.getenv("RAG_PROVIDER") or "auto").strip().lower()

    if requested == "auto":
        if openai_key:
            provider = "openai"
        elif gemini_key:
            provider = "gemini"
        elif anthropic_key:
            provider = "anthropic"
        else:
            provider = "offline"
    elif requested in {"openai", "gemini", "anthropic", "offline"}:
        provider = requested
    else:
        raise ValueError(f"Unsupported RAG_PROVIDER: {requested!r}")

    # Pick embedding backend: prefer matching API key if available, else local TF-IDF dense projection.
    if provider == "openai" and openai_key:
        embed_provider = "openai"
    elif provider == "gemini" and gemini_key:
        embed_provider = "gemini"
    elif openai_key:
        embed_provider = "openai"
    elif gemini_key:
        embed_provider = "gemini"
    else:
        embed_provider = "tfidf"

    return ProviderConfig(
        provider=provider,
        embed_provider=embed_provider,
        openai_api_key=openai_key,
        openai_chat_model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"),
        openai_embed_model=os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small"),
        gemini_api_key=gemini_key,
        gemini_chat_model=os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite"),
        gemini_embed_model=os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001"),
        anthropic_api_key=anthropic_key,
        anthropic_chat_model=os.getenv("ANTHROPIC_CHAT_MODEL", "claude-3-5-haiku-latest"),
    )
