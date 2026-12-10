#!/usr/bin/env python3
"""Run the RAG Answer Quality evaluation matrix and generate markdown + JSON reports."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rag_lab.config import CORPUS_DIR, EVAL_DATASET_PATH, RESULTS_DIR, load_config
from rag_lab.evaluator import run_experiment
from rag_lab.llm_client import LLMClient

DEFAULT_EXPERIMENTS = [
    {"label": "BM25 (fixed-260)", "retriever_mode": "bm25", "chunk_strategy": "fixed", "chunk_size": 260, "chunk_overlap": 40, "top_k": 4},
    {"label": "BM25 (heading-700)", "retriever_mode": "bm25", "chunk_strategy": "heading", "chunk_size": 700, "chunk_overlap": 100, "top_k": 4},
    {"label": "Dense (heading-700)", "retriever_mode": "dense", "chunk_strategy": "heading", "chunk_size": 700, "chunk_overlap": 100, "top_k": 4},
    {"label": "Hybrid RRF (heading-700)", "retriever_mode": "hybrid", "chunk_strategy": "heading", "chunk_size": 700, "chunk_overlap": 100, "top_k": 4},
    {"label": "Hybrid RRF + Version Boost (heading-700)", "retriever_mode": "hybrid_versioned", "chunk_strategy": "heading", "chunk_size": 700, "chunk_overlap": 100, "top_k": 4},
]


def _fmt_pct(val: float | None) -> str:
    if val is None:
        return "N/A (offline)"
    return f"{val * 100:.1f}%"


def _fmt_num(val: float | None) -> str:
    if val is None:
        return "N/A (offline)"
    return f"{val:.3f}"


def render_markdown_report(experiments: list[tuple[str, dict]]) -> str:
    """Format experiment summaries and per-category breakdown into a clean Markdown report."""
    first_cfg = experiments[0][1]["config"]
    lines = [
        "# RAG Evaluation Results Table",
        "",
        f"- **Corpus**: {first_cfg['num_docs']} Meridian Workspace docs",
        f"- **Provider / Chat Model**: `{first_cfg['provider']}` / `{first_cfg['chat_model']}`",
        f"- **Top-K**: `{first_cfg['top_k']}`",
        "",
        "## Overall Matrix",
        "",
        "| Experiment | Retriever | Chunks | Hit@4 | Recall@4 | MRR@4 | Evidence Hit@4 | Valid Citations | Numeric Grounding | Abstention Acc | Faithfulness (LLM Judge) | Correctness (LLM Judge) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for label, exp in experiments:
        cfg = exp["config"]
        m = exp["metrics"]
        lines.append(
            f"| {label} | `{cfg['retriever']}` | {cfg['num_chunks']} | "
            f"{_fmt_pct(m['hit_at_k'])} | {_fmt_pct(m['recall_at_k'])} | {_fmt_num(m['mrr_at_k'])} | "
            f"{_fmt_pct(m['evidence_hit_at_k'])} | {_fmt_pct(m['valid_citation_rate'])} | "
            f"{_fmt_pct(m['numeric_grounding_rate'])} | {_fmt_pct(m['abstention_accuracy'])} | "
            f"{_fmt_pct(m['faithfulness'])} | {_fmt_pct(m['answer_correctness'])} |"
        )

    # Category breakdown for the final (best) configuration
    best_label, best_exp = experiments[-1]
    lines.extend([
        "",
        f"## Per-Category Breakdown (`{best_label}`)",
        "",
        "| Category | Cases | Hit@4 | Recall@4 | Evidence Hit@4 | Numeric Grounding | Faithfulness | Failure Tags Observed |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ])

    by_cat: dict[str, list[dict]] = {}
    for c in best_exp["cases"]:
        by_cat.setdefault(c["category"], []).append(c)

    for cat, items in by_cat.items():
        n = len(items)
        hit = sum(c["hit_at_k"] for c in items) / n
        rec = sum(c["recall_at_k"] for c in items) / n
        ev = sum(c["evidence_hit_at_k"] for c in items) / n
        ng = sum(c["numeric_grounding_rate"] for c in items) / n
        f_vals = [c["faithfulness_score"] for c in items if c["faithfulness_score"] is not None]
        faith_str = _fmt_pct(sum(f_vals) / len(f_vals)) if f_vals else "N/A (offline)"
        tags = sorted({tag for c in items for tag in c["failure_reasons"]})
        tags_str = ", ".join(f"`{t}`" for t in tags) if tags else "none"
        lines.append(
            f"| `{cat}` | {n} | {_fmt_pct(hit)} | {_fmt_pct(rec)} | {_fmt_pct(ev)} | "
            f"{_fmt_pct(ng)} | {faith_str} | {tags_str} |"
        )

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run RAG retrieval & faithfulness evaluation matrix.")
    parser.add_argument("--provider", default=None, help="auto | openai | gemini | anthropic | offline")
    parser.add_argument("--corpus-dir", type=Path, default=CORPUS_DIR)
    parser.add_argument("--dataset", type=Path, default=EVAL_DATASET_PATH)
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()

    cfg = load_config(provider_override=args.provider)
    llm_client = LLMClient(cfg)

    print(
        f"Running eval matrix with provider={cfg.provider}, embed_provider={cfg.embed_provider}, chat_model={llm_client.active_chat_model}",
        file=sys.stderr,
    )

    experiments: list[tuple[str, dict]] = []
    for spec in DEFAULT_EXPERIMENTS:
        print(f"  -> {spec['label']} ...", file=sys.stderr)
        result = run_experiment(
            corpus_dir=args.corpus_dir,
            dataset_path=args.dataset,
            retriever_mode=spec["retriever_mode"],
            chunk_strategy=spec["chunk_strategy"],
            chunk_size=spec["chunk_size"],
            chunk_overlap=spec["chunk_overlap"],
            top_k=spec["top_k"],
            llm_client=llm_client,
        )
        experiments.append((spec["label"], result))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    md_report = render_markdown_report(experiments)
    md_path = args.out_dir / "results_table.md"
    json_path = args.out_dir / "eval_report.json"

    md_path.write_text(md_report, encoding="utf-8")
    json_path.write_text(
        json.dumps([{"label": lbl, **res} for lbl, res in experiments], indent=2),
        encoding="utf-8",
    )

    print(md_report)
    print(f"\nSaved {md_path} and {json_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
