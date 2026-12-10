"""Grounded RAG answer generator with inline citations and abstention handling."""

from __future__ import annotations

import re

from rag_lab.llm_client import LLMClient
from rag_lab.models import GeneratedAnswer, RetrievedChunk
from rag_lab.retrievers import tokenize

CITATION_RE = re.compile(r"\[([a-zA-Z0-9_.-]+#[a-zA-Z0-9_.-]+(?:\s*[,;]\s*[a-zA-Z0-9_.-]+#[a-zA-Z0-9_.-]+)*)\]")
CHUNK_ID_RE = re.compile(r"[a-zA-Z0-9_.-]+#[a-zA-Z0-9_.-]+")


def extract_citations(text: str) -> list[str]:
    """Extract unique chunk IDs from single or comma-separated bracket citations."""
    cited: list[str] = []
    for group in CITATION_RE.findall(text):
        cited.extend(CHUNK_ID_RE.findall(group))
    return list(dict.fromkeys(cited))
ABSTAIN_PHRASE = "Insufficient information in the provided documents."

RAG_SYSTEM_PROMPT = """You are a strict technical documentation assistant for Meridian Workspace.
Answer the user's question using ONLY the retrieved context chunks provided below.

Rules:
1. Every factual statement MUST end with an inline citation using the exact chunk ID in square brackets, e.g. [08_release_notes_v3#c01].
2. If the context contains both a legacy v2.1 specification and a newer v3.0 specification that explicitly supersedes it, follow the newer v3.0 specification and cite it.
3. If the retrieved context does NOT contain enough information to answer the question reliably, respond with exactly:
   Insufficient information in the provided documents.
   Followed optionally by one short sentence explaining what is missing. Do NOT guess or rely on outside knowledge.
4. Be concise, precise, and preserve exact numbers, headers, and error codes."""


def format_context(retrieved: list[RetrievedChunk]) -> str:
    """Format retrieved chunks into a numbered prompt block with explicit chunk IDs."""
    blocks = []
    for item in retrieved:
        c = item.chunk
        blocks.append(
            f"### CHUNK {c.chunk_id} (doc={c.doc_id}, version={c.version}, effective={c.effective_date}, score={item.score})\n"
            f"{c.text}"
        )
    return "\n\n".join(blocks)


def _offline_extractive_answer(question: str, retrieved: list[RetrievedChunk]) -> GeneratedAnswer:
    """Deterministic extractive fallback for zero-API testing and retrieval-only runs."""
    q_terms = set(tokenize(question))
    stop = {"what", "is", "the", "are", "for", "how", "when", "does", "do", "can", "a", "an", "in", "of", "to", "and", "or"}
    content_terms = {t for t in q_terms if t not in stop and len(t) > 1}

    best_sentences: list[tuple[float, str, str]] = []
    for item in retrieved:
        cid = item.chunk.chunk_id
        # Split on sentence boundaries or bullet newlines while skipping metadata header lines.
        lines = [ln.strip() for ln in item.chunk.text.splitlines() if ln.strip() and not ln.startswith("[")]
        for line in lines:
            if line.startswith("#"):
                continue
            line_terms = set(tokenize(line))
            if not content_terms:
                overlap = 0.0
            else:
                overlap = len(content_terms & line_terms) / len(content_terms)
            if overlap > 0:
                score = overlap + (0.05 / item.rank)
                best_sentences.append((score, line.lstrip("- "), cid))

    best_sentences.sort(key=lambda x: x[0], reverse=True)
    if not best_sentences or best_sentences[0][0] < 0.28:
        return GeneratedAnswer(
            answer=ABSTAIN_PHRASE,
            abstained=True,
            cited_chunk_ids=[],
            provider="offline",
            model="extractive-offline",
        )

    chosen = best_sentences[:2]
    parts = [f"{sent.rstrip('.')} [{cid}]." for _, sent, cid in chosen]
    cited = list(dict.fromkeys(cid for _, _, cid in chosen))
    return GeneratedAnswer(
        answer=" ".join(parts),
        abstained=False,
        cited_chunk_ids=cited,
        provider="offline",
        model="extractive-offline",
    )


def generate_answer(
    question: str,
    retrieved: list[RetrievedChunk],
    llm_client: LLMClient | None = None,
) -> GeneratedAnswer:
    """Generate a cited answer from retrieved chunks using the configured LLM or offline fallback."""
    if llm_client is None or llm_client.config.provider == "offline":
        return _offline_extractive_answer(question, retrieved)

    context_block = format_context(retrieved)
    user_prompt = f"Question: {question}\n\nRetrieved Context:\n{context_block}"
    raw_answer = llm_client.chat(RAG_SYSTEM_PROMPT, user_prompt, temperature=0.0)
    abstained = ABSTAIN_PHRASE.lower() in raw_answer.lower() or "insufficient information" in raw_answer.lower()
    cited_ids = extract_citations(raw_answer)
    return GeneratedAnswer(
        answer=raw_answer,
        abstained=abstained,
        cited_chunk_ids=cited_ids,
        provider=llm_client.config.provider,
        model=llm_client.active_chat_model,
    )
