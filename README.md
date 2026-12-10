# UrSpayce AI Labs — RAG Answer Quality Lab

A self-contained retrieval-augmented Q&A system and evaluation harness over a **24-document Meridian Workspace engineering & policy corpus**, designed to measure **retrieval hit-rate/evidence recall** and **claim-level answer faithfulness** — and to expose real failure modes rather than hide behind aggregate `Hit@K`.

## Repository Structure

```text
urspayce-rag-eval-lab/
├── data/
│   ├── corpus/                  # 24 Markdown docs with frontmatter (auth, API v2/v3, billing, SLAs, postmortems, runbooks)
│   └── eval_dataset.json        # 28 evaluation cases across 7 failure categories (incl. 4 unanswerable negative controls)
├── docs/
│   └── FAILURE_ANALYSIS.md      # One-page postmortem of what failed and why
├── results/
│   ├── results_table.md         # Generated Markdown results matrix & per-category breakdown
│   └── eval_report.json         # Full per-query trace (retrieved chunks, answers, claim verdicts, failure tags)
├── scripts/
│   ├── run_eval.py              # Runs the 5-configuration ablation matrix and writes results/
│   └── ask.py                   # Interactive CLI Q&A over the corpus with citation & grounding telemetry
├── src/rag_lab/
│   ├── config.py                # .env loader & auto-provider selection (OpenAI / Gemini / Anthropic / offline)
│   ├── corpus.py                # Frontmatter parser + fixed-window vs. heading-aware chunking
│   ├── llm_client.py            # Unified httpx client for OpenAI, Gemini, Anthropic + disk-cached embeddings
│   ├── retrievers.py            # Okapi BM25, TF-IDF Dense, API Dense Embeddings, Hybrid RRF (+ version boost)
│   ├── generator.py             # Grounded RAG prompt with strict [chunk_id] citations & abstention rule
│   └── evaluator.py             # Hit@K, Recall@K, MRR@K, Evidence Hit@K, deterministic grounding, & LLM-as-judge NLI
└── tests/
    └── test_rag_lab.py          # Unit & end-to-end offline pipeline tests
```

## Quickstart & Run Steps

### 1. Install dependencies
Requires Python `>= 3.10`.
```bash
pip install -e ".[dev]"
# or with uv:
uv pip install -e ".[dev]"
```

### 2. Configure an API key (optional for retrieval ablation, required for LLM generation & LLM-as-judge)
Copy `.env.example` to `.env` and add **any one** of `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `ANTHROPIC_API_KEY`:
```bash
cp .env.example .env
```
- If `OPENAI_API_KEY` or `GEMINI_API_KEY` is set, `Dense` and `Hybrid RRF` automatically use real API embeddings (cached under `.cache/embeddings/`) plus live LLM generation and claim-level NLI judging.
- If `ANTHROPIC_API_KEY` is set without an OpenAI/Gemini key, Claude handles generation and NLI judging while dense retrieval uses the local TF-IDF cosine baseline.
- If **no** key is set (or `--provider offline` is passed), retrieval ablations and deterministic grounding checks still run end-to-end without making external calls (`Faithfulness` and `Correctness` are explicitly reported as `N/A (offline)`).

### 3. Run unit & integration tests
```bash
pytest -v
```

### 4. Run the full evaluation matrix
```bash
# Auto-detect provider from .env (runs live LLM + LLM-as-judge when a key is present):
python3 scripts/run_eval.py

# Or explicitly select a provider:
python3 scripts/run_eval.py --provider openai
python3 scripts/run_eval.py --provider gemini
python3 scripts/run_eval.py --provider anthropic
python3 scripts/run_eval.py --provider offline
```
This writes updated reports to [`results/results_table.md`](results/results_table.md) and [`results/eval_report.json`](results/eval_report.json).

### 5. Query the RAG pipeline directly
```bash
python3 scripts/ask.py "What are the current v3.0 REST API rate limits for Pro and Enterprise?"
python3 scripts/ask.py "What triggers ERR_WS_4291?" --retriever hybrid
```

## What the Evaluation Measures

| Metric | What it tests |
|---|---|
| `Hit@4` | At least one expected `doc_id` appears in top-4 retrieved chunks |
| `Recall@4` | Fraction of all required `doc_id`s retrieved (exposes multi-hop gaps) |
| `MRR@4` | Mean Reciprocal Rank of the first relevant document |
| `Evidence Hit@4` | Fraction of required ground-truth evidence spans actually present inside top-4 chunk text (exposes chunk-boundary splitting even when `Hit@4 = 100%`) |
| `Valid Citations` | Fraction of inline `[chunk_id]` citations that exist in the retrieved top-4 context |
| `Numeric Grounding` | Fraction of numbers, percentages, headers, and error codes in the answer that appear verbatim in retrieved chunks |
| `Abstention Acc` | Rate at which the model refuses to answer the 4 unanswerable negative-control questions |
| `Faithfulness (LLM Judge)` | Claim-level NLI (`SUPPORTED / total_claims`) judged strictly against retrieved chunks |
| `Correctness (LLM Judge)` | Key-fact accuracy against the gold reference answer |

## Key Takeaways (Live Gemini Run — See [`docs/FAILURE_ANALYSIS.md`](docs/FAILURE_ANALYSIS.md))
Running `python3 scripts/run_eval.py --provider gemini` (`gemini-3.5-flash-lite` + `gemini-embedding-001`) across all 5 configurations produced:
1. **`Hit@4` hides chunking collapse (`BM25 fixed-260`):** Scored `100.0% Hit@4` and `100.0% Faithfulness`, yet `Evidence Hit@4` dropped to `87.2%` and **Correctness fell to `63.7%`** because truncated 260-char slices forced 8 false abstentions.
2. **Hybrid RRF (`heading-700`) leads cleanly:** Achieved **`100.0% Hit@4`**, **`1.000 MRR@4`**, **`100.0% Evidence Hit@4`**, **`100.0% Faithfulness`**, **`100.0% Abstention Acc`**, and **`99.2% Correctness`** (fixing both `Dense`'s `Q12` rank-4 false abstention and `fixed-260`'s truncation).
3. **Global version boosting causes collateral damage:** Penalizing `v2` docs globally dropped `Hit@4` and `Correctness` to `95.8%` by pushing historical postmortem `19_postmortem_2025_11_cache` (`v2.1`) out of top-4 on `Q07`.

## AI-Assisted Development

This project was developed by me using **Antigravity (Gemini 4 Hydrogen)** as an AI development assistant. I was actively involved throughout the development process, making key technical decisions, guiding implementation, reviewing the generated code, testing functionality, and refining the final deliverables.

- **My contributions:** Selected the RAG Answer Quality Lab track, defined the project requirements, designed the overall approach, configured multi-provider API support (OpenAI, Gemini, and Anthropic), and reviewed the architecture and implementation.
- **AI-assisted development:** Used Antigravity to accelerate the creation of the 24-document Meridian corpus, 28-case evaluation dataset, modular Python package, CLI scripts, and pytest suite.
- **Validation and ownership:** Ran the test suite and live CLI evaluations, examined the generated evaluation reports, and used the actual results to develop the failure analysis.

I used AI as a development assistant to improve productivity, not as a substitute for understanding. I understand the project's architecture, implementation, evaluation workflow, and key design decisions, and can explain the code and reasoning behind it.
