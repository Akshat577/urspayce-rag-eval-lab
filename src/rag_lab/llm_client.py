"""Unified HTTP client for OpenAI, Gemini, and Anthropic chat + embeddings with disk cache."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import httpx

from rag_lab.config import CACHE_DIR, ProviderConfig

RETRY_IN_RE = re.compile(r"retry in (\d+(?:\.\d+)?)s", re.IGNORECASE)


def _post_with_retry(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    params: dict[str, str] | None = None,
    timeout: float = 45.0,
    max_retries: int = 6,
) -> dict[str, Any]:
    """POST JSON with Retry-After parsing and exponential backoff on 429/5xx errors."""
    last_error: Exception | None = None
    for attempt in range(max_retries):
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, headers=headers, params=params, json=payload)
            if resp.status_code in {429, 500, 502, 503, 504}:
                wait_s = 2.0 * (2**attempt)
                if resp.status_code == 429:
                    retry_hdr = resp.headers.get("Retry-After")
                    if retry_hdr and retry_hdr.isdigit():
                        wait_s = max(wait_s, float(retry_hdr) + 1.0)
                    match = RETRY_IN_RE.search(resp.text)
                    if match:
                        wait_s = max(wait_s, float(match.group(1)) + 1.5)
                time.sleep(min(wait_s, 70.0))
                last_error = httpx.HTTPStatusError(
                    f"HTTP {resp.status_code}: {resp.text[:300]}",
                    request=resp.request,
                    response=resp,
                )
                continue
            resp.raise_for_status()
            return resp.json()
        except httpx.RequestError as exc:
            last_error = exc
            time.sleep(min(2.0 * (2**attempt), 30.0))
    raise RuntimeError(f"API request failed after {max_retries} attempts: {last_error}")


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract a JSON object from an LLM response, stripping optional markdown fences."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"No JSON object found in model output: {raw_text[:200]}")
    return json.loads(text[start : end + 1])


class LLMClient:
    """Thin multi-provider wrapper over OpenAI, Gemini, and Anthropic REST APIs."""

    def __init__(self, config: ProviderConfig, cache_dir: Path | None = None) -> None:
        self.config = config
        base_cache = cache_dir or CACHE_DIR
        self.cache_dir = base_cache / "embeddings"
        self.chat_cache_dir = base_cache / "chat"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.chat_cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache_lock = threading.Lock()
        self._pace_lock = threading.Lock()
        self._last_chat_ts = 0.0
        default_interval = 4.2 if (config.provider == "gemini" and os.getenv("GEMINI_RPM_UNLIMITED") != "1") else 0.0
        self._min_chat_interval_s = float(os.getenv("CHAT_MIN_INTERVAL_S", str(default_interval)))

    @property
    def active_chat_model(self) -> str:
        if self.config.provider == "openai":
            return self.config.openai_chat_model
        if self.config.provider == "gemini":
            return self.config.gemini_chat_model
        if self.config.provider == "anthropic":
            return self.config.anthropic_chat_model
        return "extractive-offline"

    def _pace_chat(self) -> None:
        if self._min_chat_interval_s <= 0:
            return
        with self._pace_lock:
            now = time.monotonic()
            elapsed = now - self._last_chat_ts
            if elapsed < self._min_chat_interval_s:
                time.sleep(self._min_chat_interval_s - elapsed)
            self._last_chat_ts = time.monotonic()

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
        """Send a single-turn chat completion request to the configured LLM provider."""
        provider = self.config.provider
        model = self.active_chat_model

        cache_file: Path | None = None
        if temperature == 0.0 and provider != "offline":
            cache_key = hashlib.sha256(f"{provider}:{model}:{system_prompt}:{user_prompt}".encode("utf-8")).hexdigest()
            cache_file = self.chat_cache_dir / f"{cache_key}.txt"
            with self._cache_lock:
                if cache_file.exists():
                    return cache_file.read_text(encoding="utf-8")

        self._pace_chat()
        result_text: str
        if provider == "openai":
            if not self.config.openai_api_key:
                raise RuntimeError("OPENAI_API_KEY is not set.")
            data = _post_with_retry(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.config.openai_api_key}"},
                payload={
                    "model": self.config.openai_chat_model,
                    "temperature": temperature,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            result_text = data["choices"][0]["message"]["content"].strip()

        elif provider == "gemini":
            if not self.config.gemini_api_key:
                raise RuntimeError("GEMINI_API_KEY is not set.")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.config.gemini_chat_model}:generateContent"
            data = _post_with_retry(
                url,
                headers={"Content-Type": "application/json"},
                params={"key": self.config.gemini_api_key},
                payload={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": temperature},
                },
            )
            parts = data["candidates"][0]["content"]["parts"]
            result_text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()

        elif provider == "anthropic":
            if not self.config.anthropic_api_key:
                raise RuntimeError("ANTHROPIC_API_KEY is not set.")
            data = _post_with_retry(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.config.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                payload={
                    "model": self.config.anthropic_chat_model,
                    "max_tokens": 1024,
                    "temperature": temperature,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
            )
            result_text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text").strip()

        else:
            raise RuntimeError(f"chat() called in offline mode (provider={provider!r}).")

        if cache_file is not None:
            with self._cache_lock:
                cache_file.write_text(result_text, encoding="utf-8")
        return result_text

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed texts using OpenAI or Gemini with SHA-256 disk caching."""
        embed_provider = self.config.embed_provider
        if embed_provider == "tfidf":
            raise RuntimeError("API embeddings requested, but no OpenAI or Gemini API key is configured.")

        model = (
            self.config.openai_embed_model
            if embed_provider == "openai"
            else self.config.gemini_embed_model
        )

        results: dict[int, list[float]] = {}
        missing_indices: list[int] = []
        missing_keys: list[str] = []

        with self._cache_lock:
            for idx, text in enumerate(texts):
                cache_key = hashlib.sha256(f"{embed_provider}:{model}:{text}".encode("utf-8")).hexdigest()
                cache_file = self.cache_dir / f"{cache_key}.json"
                if cache_file.exists():
                    results[idx] = json.loads(cache_file.read_text(encoding="utf-8"))
                else:
                    missing_indices.append(idx)
                    missing_keys.append(cache_key)

        if missing_indices:
            missing_texts = [texts[i] for i in missing_indices]
            if embed_provider == "openai":
                vectors = self._embed_openai(missing_texts, model)
            else:
                vectors = self._embed_gemini(missing_texts, model)

            with self._cache_lock:
                for idx, cache_key, vec in zip(missing_indices, missing_keys, vectors):
                    results[idx] = vec
                    (self.cache_dir / f"{cache_key}.json").write_text(json.dumps(vec), encoding="utf-8")

        return [results[i] for i in range(len(texts))]

    def _embed_openai(self, texts: list[str], model: str) -> list[list[float]]:
        assert self.config.openai_api_key
        vectors: list[list[float]] = []
        batch_size = 64
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            data = _post_with_retry(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self.config.openai_api_key}"},
                payload={"model": model, "input": batch},
            )
            ordered = sorted(data["data"], key=lambda item: item["index"])
            vectors.extend(item["embedding"] for item in ordered)
        return vectors

    def _embed_gemini(self, texts: list[str], model: str) -> list[list[float]]:
        assert self.config.gemini_api_key
        vectors: list[list[float]] = []
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
        batch_size = 50
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            requests = [
                {"model": f"models/{model}", "content": {"parts": [{"text": t}]}}
                for t in batch
            ]
            data = _post_with_retry(
                url,
                headers={"Content-Type": "application/json"},
                params={"key": self.config.gemini_api_key},
                payload={"requests": requests},
            )
            vectors.extend(item["values"] for item in data["embeddings"])
        return vectors
