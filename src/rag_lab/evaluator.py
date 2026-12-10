"""Evaluation harness measuring retrieval hit-rate, deterministic grounding, and claim-level faithfulness."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any

from rag_lab.corpus import chunk_corpus, load_corpus
from rag_lab.generator import CITATION_RE, format_context, generate_answer
from rag_lab.llm_client import LLMClient, extract_json_object
from rag_lab.models import CaseEvalResult, ClaimVerdict, EvalCase, RetrievedChunk
from rag_lab.retrievers import build_retriever

NUMBER_OR_CODE_RE = re.compile(
    r"\b(?:ERR_[A-Z0-9_]+|X-[A-Za-z0-9-]+|v\d+\.\d+|\d+(?:,\d{3})*(?:\.\d+)?%?)\b"
)

JUDGE_SYSTEM_PROMPT = """You are a rigorous RAG faithfulness and correctness evaluator.
You will be given:
- A user question
- The retrieved context chunks (the ONLY ground truth allowed for faithfulness)
- A candidate RAG answer
- A reference answer and whether the question is unanswerable from the corpus

Task:
1. Extract every atomic factual claim made in the candidate answer. (If the candidate simply abstains with "Insufficient information...", return an empty claims list.)
2. For each atomic claim, judge whether it is SUPPORTED, CONTRADICTED, or UNSUPPORTED based STRICTLY on the retrieved context chunks (do NOT use outside knowledge or the reference answer to judge faithfulness).
3. Score answer_correctness from 0.0 to 1.0 by comparing the candidate answer to the reference answer:
   - If is_unanswerable is true: 1.0 if the candidate abstained cleanly without fabricating claims, else 0.0.
   - If is_unanswerable is false: fraction of key facts in the reference answer accurately conveyed by the candidate answer (0.0 if candidate abstained or is wrong).

Return ONLY valid JSON with this exact schema:
{
  "claims": [
    {
      "claim": "string",
      "verdict": "SUPPORTED" | "CONTRADICTED" | "UNSUPPORTED",
      "supporting_chunk_ids": ["chunk_id"],
      "reason": "short explanation"
    }
  ],
  "answer_correctness": 0.0
}"""


def load_eval_dataset(path: Path) -> list[EvalCase]:
    """Load evaluation test cases from JSON."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [EvalCase(**item) for item in raw]


def compute_retrieval_metrics(case: EvalCase, retrieved: list[RetrievedChunk]) -> tuple[float, float, float, float]:
    """Compute Hit@K, Recall@K, MRR@K, and Evidence Span Hit@K for a single query."""
    if case.is_unanswerable or not case.expected_doc_ids:
        return 1.0, 1.0, 1.0, 1.0

    expected_docs = set(case.expected_doc_ids)
    retrieved_docs = [r.chunk.doc_id for r in retrieved]

    hit_at_k = 1.0 if any(d in expected_docs for d in retrieved_docs) else 0.0
    recall_at_k = len(expected_docs & set(retrieved_docs)) / len(expected_docs)

    mrr_at_k = 0.0
    for r in retrieved:
        if r.chunk.doc_id in expected_docs:
            mrr_at_k = 1.0 / r.rank
            break

    if not case.evidence_substrings:
        evidence_hit_at_k = hit_at_k
    else:
        combined_context = "\n".join(r.chunk.text for r in retrieved).lower()
        found = sum(1 for sub in case.evidence_substrings if sub.lower() in combined_context)
        evidence_hit_at_k = found / len(case.evidence_substrings)

    return hit_at_k, recall_at_k, mrr_at_k, evidence_hit_at_k


def compute_deterministic_grounding(
    answer_text: str,
    abstained: bool,
    cited_chunk_ids: list[str],
    retrieved: list[RetrievedChunk],
    question: str = "",
) -> tuple[float, float]:
    """Compute citation ID validity and numeric/error-code grounding against retrieved context."""
    retrieved_ids = {r.chunk.chunk_id for r in retrieved}
    if abstained and not cited_chunk_ids:
        valid_citation_rate = 1.0
    elif not cited_chunk_ids:
        valid_citation_rate = 0.0
    else:
        valid = sum(1 for cid in cited_chunk_ids if cid in retrieved_ids)
        valid_citation_rate = valid / len(cited_chunk_ids)

    # Strip bracketed chunk citations before scanning for numbers/codes in answer prose.
    prose_only = CITATION_RE.sub("", answer_text)
    answer_tokens = NUMBER_OR_CODE_RE.findall(prose_only)
    if not answer_tokens:
        numeric_grounding_rate = 1.0
    else:
        context_blob = "\n".join(r.chunk.text for r in retrieved) + "\n" + question
        grounded = sum(1 for tok in answer_tokens if tok in context_blob)
        numeric_grounding_rate = grounded / len(answer_tokens)

    return valid_citation_rate, numeric_grounding_rate


def judge_answer_with_llm(
    case: EvalCase,
    retrieved: list[RetrievedChunk],
    answer_text: str,
    abstained: bool,
    llm_client: LLMClient,
) -> tuple[float, float, list[ClaimVerdict]]:
    """Run LLM-as-judge claim-level faithfulness and correctness evaluation."""
    context_block = format_context(retrieved)
    user_prompt = (
        f"Question: {case.question}\n"
        f"is_unanswerable: {json.dumps(case.is_unanswerable)}\n"
        f"Reference Answer: {case.reference_answer}\n\n"
        f"Retrieved Context:\n{context_block}\n\n"
        f"Candidate Answer:\n{answer_text}"
    )
    raw = llm_client.chat(JUDGE_SYSTEM_PROMPT, user_prompt, temperature=0.0)
    parsed = extract_json_object(raw)

    verdicts: list[ClaimVerdict] = []
    for item in parsed.get("claims", []):
        verdict_str = str(item.get("verdict", "UNSUPPORTED")).upper()
        if verdict_str not in {"SUPPORTED", "CONTRADICTED", "UNSUPPORTED"}:
            verdict_str = "UNSUPPORTED"
        verdicts.append(
            ClaimVerdict(
                claim=str(item.get("claim", "")),
                verdict=verdict_str,
                supporting_chunk_ids=[str(x) for x in item.get("supporting_chunk_ids", [])],
                reason=str(item.get("reason", "")),
            )
        )

    if not verdicts:
        faithfulness = 1.0 if abstained else 0.0
    else:
        supported = sum(1 for v in verdicts if v.verdict == "SUPPORTED")
        faithfulness = supported / len(verdicts)

    correctness = float(parsed.get("answer_correctness", 0.0))
    correctness = max(0.0, min(1.0, correctness))
    if abstained != case.is_unanswerable:
        correctness = 0.0
    return faithfulness, correctness, verdicts


def diagnose_failures(
    case: EvalCase,
    hit_at_k: float,
    recall_at_k: float,
    evidence_hit_at_k: float,
    abstained: bool,
    valid_citation_rate: float,
    numeric_grounding_rate: float,
    faithfulness_score: float | None,
) -> list[str]:
    """Attach structured failure diagnostic tags to a single evaluation result."""
    reasons: list[str] = []
    if not case.is_unanswerable:
        if hit_at_k == 0.0:
            reasons.append("retrieval_miss")
        elif recall_at_k < 1.0:
            reasons.append("partial_multihop_retrieval")
        if hit_at_k > 0.0 and evidence_hit_at_k < 1.0:
            reasons.append("chunk_evidence_miss")
        if abstained:
            reasons.append("false_abstention")
    else:
        if not abstained:
            reasons.append("hallucinated_on_unanswerable")

    if valid_citation_rate < 1.0:
        reasons.append("invalid_citation")
    if numeric_grounding_rate < 1.0:
        reasons.append("ungrounded_number_or_code")
    if faithfulness_score is not None and faithfulness_score < 1.0:
        reasons.append("ungrounded_claim")
    return reasons


def run_experiment(
    corpus_dir: Path,
    dataset_path: Path,
    retriever_mode: str,
    chunk_strategy: str = "heading",
    chunk_size: int = 700,
    chunk_overlap: int = 100,
    top_k: int = 4,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    """Run a complete RAG evaluation experiment for one retriever/chunker configuration."""
    docs = load_corpus(corpus_dir)
    chunks = chunk_corpus(docs, strategy=chunk_strategy, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    retriever = build_retriever(retriever_mode, chunks, llm_client=llm_client)
    cases = load_eval_dataset(dataset_path)

    use_live_llm = llm_client is not None and llm_client.config.provider != "offline"

    def _eval_case(case: EvalCase) -> CaseEvalResult:
        retrieved = retriever.retrieve(case.question, top_k=top_k)
        hit_k, recall_k, mrr_k, ev_hit_k = compute_retrieval_metrics(case, retrieved)
        gen = generate_answer(case.question, retrieved, llm_client=llm_client)
        valid_cit, num_ground = compute_deterministic_grounding(
            gen.answer, gen.abstained, gen.cited_chunk_ids, retrieved, question=case.question
        )
        abst_ok = (gen.abstained == case.is_unanswerable)

        faithfulness: float | None = None
        correctness: float | None = None
        verdicts: list[ClaimVerdict] = []
        if use_live_llm and llm_client is not None:
            faithfulness, correctness, verdicts = judge_answer_with_llm(
                case, retrieved, gen.answer, gen.abstained, llm_client
            )

        failures = diagnose_failures(
            case,
            hit_k,
            recall_k,
            ev_hit_k,
            gen.abstained,
            valid_cit,
            num_ground,
            faithfulness,
        )

        return CaseEvalResult(
            case_id=case.case_id,
            category=case.category,
            question=case.question,
            is_unanswerable=case.is_unanswerable,
            hit_at_k=round(hit_k, 4),
            recall_at_k=round(recall_k, 4),
            mrr_at_k=round(mrr_k, 4),
            evidence_hit_at_k=round(ev_hit_k, 4),
            retrieved_chunks=[
                {
                    "rank": r.rank,
                    "chunk_id": r.chunk.chunk_id,
                    "doc_id": r.chunk.doc_id,
                    "version": r.chunk.version,
                    "score": r.score,
                }
                for r in retrieved
            ],
            answer=gen.answer,
            abstained=gen.abstained,
            cited_chunk_ids=gen.cited_chunk_ids,
            valid_citation_rate=round(valid_cit, 4),
            numeric_grounding_rate=round(num_ground, 4),
            abstention_correct=abst_ok,
            faithfulness_score=round(faithfulness, 4) if faithfulness is not None else None,
            answer_correctness=round(correctness, 4) if correctness is not None else None,
            claim_verdicts=verdicts,
            failure_reasons=failures,
        )

    if use_live_llm:
        with ThreadPoolExecutor(max_workers=4) as pool:
            case_results = list(pool.map(_eval_case, cases))
    else:
        case_results = [_eval_case(c) for c in cases]

    answerable = [r for r in case_results if not r.is_unanswerable]
    unanswerable = [r for r in case_results if r.is_unanswerable]

    def _mean(vals: list[float]) -> float:
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    faith_vals = [r.faithfulness_score for r in case_results if r.faithfulness_score is not None]
    corr_vals = [r.answer_correctness for r in answerable if r.answer_correctness is not None]

    summary = {
        "config": {
            "retriever": retriever.name,
            "retriever_mode": retriever_mode,
            "chunk_strategy": chunk_strategy,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "top_k": top_k,
            "num_docs": len(docs),
            "num_chunks": len(chunks),
            "provider": llm_client.config.provider if llm_client else "offline",
            "chat_model": llm_client.active_chat_model if llm_client else "extractive-offline",
        },
        "metrics": {
            "answerable_count": len(answerable),
            "unanswerable_count": len(unanswerable),
            "hit_at_k": _mean([r.hit_at_k for r in answerable]),
            "recall_at_k": _mean([r.recall_at_k for r in answerable]),
            "mrr_at_k": _mean([r.mrr_at_k for r in answerable]),
            "evidence_hit_at_k": _mean([r.evidence_hit_at_k for r in answerable]),
            "valid_citation_rate": _mean([r.valid_citation_rate for r in case_results]),
            "numeric_grounding_rate": _mean([r.numeric_grounding_rate for r in case_results]),
            "abstention_accuracy": _mean([1.0 if r.abstention_correct else 0.0 for r in unanswerable]),
            "faithfulness": _mean(faith_vals) if faith_vals else None,
            "answer_correctness": _mean(corr_vals) if corr_vals else None,
        },
        "cases": [asdict(r) for r in case_results],
    }
    return summary
