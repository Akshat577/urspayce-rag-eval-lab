"""Shared data models for the RAG Answer Quality Lab."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Document:
    """A source markdown document with parsed frontmatter metadata."""

    doc_id: str
    title: str
    category: str
    version: str
    effective_date: str
    body: str
    path: str


@dataclass(frozen=True)
class Chunk:
    """A retrievable text chunk derived from a Document."""

    chunk_id: str
    doc_id: str
    title: str
    section: str
    version: str
    effective_date: str
    text: str
    char_start: int
    char_end: int


@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk paired with its retrieval score and rank (1-indexed)."""

    chunk: Chunk
    score: float
    rank: int


@dataclass(frozen=True)
class GeneratedAnswer:
    """Output of the RAG generator."""

    answer: str
    abstained: bool
    cited_chunk_ids: list[str]
    provider: str
    model: str


@dataclass(frozen=True)
class EvalCase:
    """A single evaluation query with ground-truth retrieval and answer metadata."""

    case_id: str
    question: str
    category: str
    expected_doc_ids: list[str]
    evidence_substrings: list[str]
    reference_answer: str
    is_unanswerable: bool = False
    notes: str = ""


@dataclass(frozen=True)
class ClaimVerdict:
    """Faithfulness verdict for a single atomic claim in an answer."""

    claim: str
    verdict: str  # "SUPPORTED" | "CONTRADICTED" | "UNSUPPORTED"
    supporting_chunk_ids: list[str] = field(default_factory=list)
    reason: str = ""


@dataclass
class CaseEvalResult:
    """Per-question evaluation metrics and full trace."""

    case_id: str
    category: str
    question: str
    is_unanswerable: bool
    hit_at_k: float
    recall_at_k: float
    mrr_at_k: float
    evidence_hit_at_k: float
    retrieved_chunks: list[dict]
    answer: str
    abstained: bool
    cited_chunk_ids: list[str]
    valid_citation_rate: float
    numeric_grounding_rate: float
    abstention_correct: bool | None
    faithfulness_score: float | None
    answer_correctness: float | None
    claim_verdicts: list[ClaimVerdict] = field(default_factory=list)
    failure_reasons: list[str] = field(default_factory=list)
