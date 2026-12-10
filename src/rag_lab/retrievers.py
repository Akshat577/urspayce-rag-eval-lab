"""Retrieval engines: BM25, TF-IDF Dense, API Dense Embeddings, and Hybrid RRF."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Protocol

import numpy as np

from rag_lab.llm_client import LLMClient
from rag_lab.models import Chunk, RetrievedChunk

# Preserve uppercase error codes (ERR_WS_4291), HTTP headers (X-Meridian-...), and version numbers.
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[_.-][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Tokenize text into normalized lowercase terms, also splitting compound identifiers."""
    lowered = text.lower()
    raw_tokens = TOKEN_RE.findall(lowered)
    tokens: list[str] = []
    for tok in raw_tokens:
        tokens.append(tok)
        if "_" in tok or "-" in tok:
            parts = [p for p in re.split(r"[_-]", tok) if p]
            if len(parts) > 1:
                tokens.extend(parts)
    return tokens


class Retriever(Protocol):
    """Protocol implemented by all retrievers in the lab."""

    name: str

    def retrieve(self, query: str, top_k: int = 5) -> list[RetrievedChunk]: ...


class BM25Retriever:
    """Okapi BM25 lexical retriever implemented without external black-box indexing."""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.name = "bm25"
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.doc_tokens = [tokenize(c.text) for c in chunks]
        self.doc_tf = [Counter(toks) for toks in self.doc_tokens]
        self.doc_lens = [len(toks) for toks in self.doc_tokens]
        self.avg_dl = sum(self.doc_lens) / len(self.doc_lens) if self.doc_lens else 1.0

        df: Counter[str] = Counter()
        for tf in self.doc_tf:
            for term in tf:
                df[term] += 1
        n_docs = len(chunks)
        self.idf = {
            term: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def retrieve(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        q_tokens = tokenize(query)
        scores: list[tuple[int, float]] = []
        for idx, tf in enumerate(self.doc_tf):
            dl = self.doc_lens[idx]
            score = 0.0
            for term in q_tokens:
                if term not in tf:
                    continue
                freq = tf[term]
                idf = self.idf.get(term, 0.0)
                denom = freq + self.k1 * (1.0 - self.b + self.b * (dl / self.avg_dl))
                score += idf * ((freq * (self.k1 + 1.0)) / denom)
            scores.append((idx, score))

        scores.sort(key=lambda pair: pair[1], reverse=True)
        return [
            RetrievedChunk(chunk=self.chunks[idx], score=round(score, 6), rank=rank)
            for rank, (idx, score) in enumerate(scores[:top_k], start=1)
        ]


class TfidfDenseRetriever:
    """Local L2-normalized TF-IDF + character n-gram cosine retriever (offline semantic baseline)."""

    def __init__(self, chunks: list[Chunk]) -> None:
        self.name = "tfidf_dense"
        self.chunks = chunks
        self.vocab: dict[str, int] = {}
        doc_features = [self._extract_features(c.text) for c in chunks]

        df: Counter[str] = Counter()
        for feats in doc_features:
            for term in feats:
                df[term] += 1

        # Keep terms appearing in at least 1 doc; compute smooth IDF.
        self.vocab = {term: idx for idx, term in enumerate(sorted(df.keys()))}
        n_docs = len(chunks)
        self.idf = np.zeros(len(self.vocab), dtype=np.float32)
        for term, idx in self.vocab.items():
            self.idf[idx] = math.log((1.0 + n_docs) / (1.0 + df[term])) + 1.0

        self.matrix = np.zeros((n_docs, len(self.vocab)), dtype=np.float32)
        for row_idx, feats in enumerate(doc_features):
            vec = self._vectorize(feats)
            self.matrix[row_idx] = vec

    @staticmethod
    def _extract_features(text: str) -> Counter[str]:
        words = tokenize(text)
        feats: Counter[str] = Counter(words)
        # Add word bigrams and character 4-grams to capture partial morphology/synonyms.
        for i in range(len(words) - 1):
            feats[f"{words[i]}::{words[i + 1]}"] += 1
        compact = re.sub(r"\s+", " ", text.lower())
        for i in range(max(0, len(compact) - 3)):
            feats[f"c4:{compact[i : i + 4]}"] += 0.25
        return feats

    def _vectorize(self, feats: Counter[str]) -> np.ndarray:
        vec = np.zeros(len(self.vocab), dtype=np.float32)
        for term, count in feats.items():
            idx = self.vocab.get(term)
            if idx is not None:
                vec[idx] = (1.0 + math.log(count)) * self.idf[idx]
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def retrieve(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        q_vec = self._vectorize(self._extract_features(query))
        sims = self.matrix @ q_vec
        top_indices = np.argsort(sims)[::-1][:top_k]
        return [
            RetrievedChunk(chunk=self.chunks[int(idx)], score=round(float(sims[int(idx)]), 6), rank=rank)
            for rank, idx in enumerate(top_indices, start=1)
        ]


class ApiEmbeddingRetriever:
    """Dense cosine retriever backed by OpenAI or Gemini embedding models."""

    def __init__(self, chunks: list[Chunk], llm_client: LLMClient) -> None:
        self.name = f"dense_{llm_client.config.embed_provider}"
        self.chunks = chunks
        self.llm_client = llm_client
        raw_vecs = llm_client.embed_texts([c.text for c in chunks])
        mat = np.asarray(raw_vecs, dtype=np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self.matrix = mat / norms

    def retrieve(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        q_raw = self.llm_client.embed_texts([query])[0]
        q_vec = np.asarray(q_raw, dtype=np.float32)
        norm = float(np.linalg.norm(q_vec))
        if norm > 0:
            q_vec /= norm
        sims = self.matrix @ q_vec
        top_indices = np.argsort(sims)[::-1][:top_k]
        return [
            RetrievedChunk(chunk=self.chunks[int(idx)], score=round(float(sims[int(idx)]), 6), rank=rank)
            for rank, idx in enumerate(top_indices, start=1)
        ]


class HybridRRFRetriever:
    """Reciprocal Rank Fusion (RRF) combining lexical BM25 and dense cosine retrieval."""

    def __init__(
        self,
        lexical: Retriever,
        dense: Retriever,
        rrf_k: int = 60,
        version_boost: bool = False,
    ) -> None:
        self.name = "hybrid_rrf_versioned" if version_boost else "hybrid_rrf"
        self.lexical = lexical
        self.dense = dense
        self.rrf_k = rrf_k
        self.version_boost = version_boost

    def retrieve(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        pool_k = max(top_k * 3, 12)
        lex_hits = self.lexical.retrieve(query, top_k=pool_k)
        dense_hits = self.dense.retrieve(query, top_k=pool_k)

        fused_scores: dict[str, float] = {}
        chunk_map: dict[str, Chunk] = {}

        for hit in lex_hits:
            cid = hit.chunk.chunk_id
            chunk_map[cid] = hit.chunk
            fused_scores[cid] = fused_scores.get(cid, 0.0) + 1.0 / (self.rrf_k + hit.rank)

        for hit in dense_hits:
            cid = hit.chunk.chunk_id
            chunk_map[cid] = hit.chunk
            fused_scores[cid] = fused_scores.get(cid, 0.0) + 1.0 / (self.rrf_k + hit.rank)

        if self.version_boost:
            for cid, chunk in chunk_map.items():
                # Gentle recency/version tie-breaker so v3.0 / 2026 docs outrank superseded v2.1 docs.
                if chunk.version.startswith("v3"):
                    fused_scores[cid] *= 1.12
                elif chunk.version.startswith("v2"):
                    fused_scores[cid] *= 0.92

        ranked = sorted(fused_scores.items(), key=lambda item: item[1], reverse=True)
        return [
            RetrievedChunk(chunk=chunk_map[cid], score=round(score, 6), rank=rank)
            for rank, (cid, score) in enumerate(ranked[:top_k], start=1)
        ]


def build_retriever(
    mode: str,
    chunks: list[Chunk],
    llm_client: LLMClient | None = None,
) -> Retriever:
    """Factory for building a named retriever configuration."""
    bm25 = BM25Retriever(chunks)
    if mode == "bm25":
        return bm25

    use_api_dense = (
        llm_client is not None and llm_client.config.embed_provider in {"openai", "gemini"}
    )
    dense: Retriever = (
        ApiEmbeddingRetriever(chunks, llm_client)
        if use_api_dense and llm_client is not None
        else TfidfDenseRetriever(chunks)
    )

    if mode == "dense":
        return dense
    if mode == "tfidf":
        return TfidfDenseRetriever(chunks)
    if mode == "hybrid":
        return HybridRRFRetriever(bm25, dense, version_boost=False)
    if mode == "hybrid_versioned":
        return HybridRRFRetriever(bm25, dense, version_boost=True)
    raise ValueError(f"Unsupported retriever mode: {mode!r}")
