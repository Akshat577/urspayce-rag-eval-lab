"""Unit and integration tests for corpus loading, chunking, retrieval, and evaluation metrics."""

from __future__ import annotations

from rag_lab.config import CORPUS_DIR, EVAL_DATASET_PATH
from rag_lab.corpus import chunk_corpus, load_corpus
from rag_lab.evaluator import (
    compute_deterministic_grounding,
    compute_retrieval_metrics,
    load_eval_dataset,
    run_experiment,
)
from rag_lab.generator import extract_citations
from rag_lab.models import EvalCase
from rag_lab.retrievers import BM25Retriever, HybridRRFRetriever, TfidfDenseRetriever, tokenize


def test_corpus_has_at_least_20_documents() -> None:
    docs = load_corpus(CORPUS_DIR)
    assert len(docs) == 24
    assert all(d.doc_id and d.title and d.body for d in docs)


def test_heading_chunking_preserves_metadata_prefix() -> None:
    docs = load_corpus(CORPUS_DIR)
    chunks = chunk_corpus(docs, strategy="heading", chunk_size=700, chunk_overlap=100)
    assert len(chunks) >= len(docs)
    for chunk in chunks:
        assert chunk.text.startswith(f"[{chunk.title} ({chunk.version}")


def test_tokenize_preserves_error_codes_and_splits_parts() -> None:
    tokens = tokenize("Error ERR_WS_4291 on X-Meridian-Idempotency-Key")
    assert "err_ws_4291" in tokens
    assert "4291" in tokens
    assert "x-meridian-idempotency-key" in tokens


def test_bm25_and_hybrid_retrieve_exact_identifier() -> None:
    docs = load_corpus(CORPUS_DIR)
    chunks = chunk_corpus(docs, strategy="heading", chunk_size=700, chunk_overlap=100)
    bm25 = BM25Retriever(chunks)
    tfidf = TfidfDenseRetriever(chunks)
    hybrid = HybridRRFRetriever(bm25, tfidf, version_boost=True)

    hits = hybrid.retrieve("What triggers ERR_WS_4291?", top_k=3)
    assert any(h.chunk.doc_id == "10_api_error_codes" for h in hits)


def test_deterministic_grounding_catches_invalid_citation_and_ungrounded_numbers() -> None:
    docs = load_corpus(CORPUS_DIR)
    chunks = chunk_corpus(docs, strategy="heading", chunk_size=700, chunk_overlap=100)
    bm25 = BM25Retriever(chunks)
    retrieved = bm25.retrieve("What is the SAML clock skew tolerance?", top_k=3)

    valid_cit, num_ground = compute_deterministic_grounding(
        answer_text="Clock skew tolerance is 999 seconds [fake_chunk#c99].",
        abstained=False,
        cited_chunk_ids=["fake_chunk#c99"],
        retrieved=retrieved,
    )
    assert valid_cit == 0.0
    assert num_ground == 0.0


def test_extract_citations_handles_comma_separated_chunks() -> None:
    cits = extract_citations("Fact A [10_api_error_codes#c01, 22_runbook_tenant_export#c01] and [03_session_tokens_jwt#c02].")
    assert cits == ["10_api_error_codes#c01", "22_runbook_tenant_export#c01", "03_session_tokens_jwt#c02"]


def test_retrieval_metrics_multihop_partial_recall() -> None:
    docs = load_corpus(CORPUS_DIR)
    chunks = chunk_corpus(docs, strategy="heading", chunk_size=700, chunk_overlap=100)
    bm25 = BM25Retriever(chunks)
    retrieved = bm25.retrieve("Pro workspace 275 GB storage overage", top_k=1)

    case = EvalCase(
        case_id="T1",
        question="test",
        category="multi_hop",
        expected_doc_ids=["13_pricing_tiers", "14_billing_overages"],
        evidence_substrings=["250 GB", "$0.18"],
        reference_answer="...",
    )
    hit_k, recall_k, mrr_k, _ = compute_retrieval_metrics(case, retrieved)
    assert hit_k in {0.0, 1.0}
    assert recall_k <= 0.5  # With top_k=1, at most 1 of 2 docs can be retrieved.
    if hit_k == 1.0:
        assert mrr_k == 1.0


def test_offline_eval_pipeline_end_to_end() -> None:
    cases = load_eval_dataset(EVAL_DATASET_PATH)
    assert len(cases) == 28
    report = run_experiment(
        corpus_dir=CORPUS_DIR,
        dataset_path=EVAL_DATASET_PATH,
        retriever_mode="hybrid_versioned",
        chunk_strategy="heading",
        chunk_size=700,
        chunk_overlap=100,
        top_k=4,
        llm_client=None,
    )
    m = report["metrics"]
    assert m["hit_at_k"] >= 0.85
    assert m["valid_citation_rate"] == 1.0
    assert m["faithfulness"] is None  # Offline mode never fabricates LLM judge scores.
