#!/usr/bin/env python3
"""Interactive / single-question CLI for querying the Meridian Workspace RAG pipeline."""

from __future__ import annotations

import argparse

from rag_lab.config import CORPUS_DIR, load_config
from rag_lab.corpus import chunk_corpus, load_corpus
from rag_lab.evaluator import compute_deterministic_grounding
from rag_lab.generator import generate_answer
from rag_lab.llm_client import LLMClient
from rag_lab.retrievers import build_retriever


def main() -> int:
    parser = argparse.ArgumentParser(description="Ask a question against the 24-document RAG corpus.")
    parser.add_argument("question", help="Question to answer.")
    parser.add_argument("--retriever", default="hybrid_versioned", choices=["bm25", "tfidf", "dense", "hybrid", "hybrid_versioned"])
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--provider", default=None, help="auto | openai | gemini | anthropic | offline")
    args = parser.parse_args()

    cfg = load_config(provider_override=args.provider)
    llm_client = LLMClient(cfg)
    docs = load_corpus(CORPUS_DIR)
    chunks = chunk_corpus(docs, strategy="heading", chunk_size=700, chunk_overlap=100)
    retriever = build_retriever(args.retriever, chunks, llm_client=llm_client)

    retrieved = retriever.retrieve(args.question, top_k=args.top_k)
    answer = generate_answer(args.question, retrieved, llm_client=llm_client)
    valid_cit, num_ground = compute_deterministic_grounding(
        answer.answer, answer.abstained, answer.cited_chunk_ids, retrieved, question=args.question
    )

    print("=== Retrieved Chunks ===")
    for r in retrieved:
        print(f"#{r.rank} [{r.chunk.chunk_id}] score={r.score} ({r.chunk.version}, {r.chunk.effective_date})")
    print("\n=== Answer ===")
    print(answer.answer)
    print(f"\n[provider={answer.provider} model={answer.model} abstained={answer.abstained} valid_citations={valid_cit:.2f} numeric_grounding={num_ground:.2f}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
