# RAG Evaluation Results Table

- **Corpus**: 24 Meridian Workspace docs
- **Provider / Chat Model**: `gemini` / `gemini-3.5-flash-lite`
- **Top-K**: `4`

## Overall Matrix

| Experiment | Retriever | Chunks | Hit@4 | Recall@4 | MRR@4 | Evidence Hit@4 | Valid Citations | Numeric Grounding | Abstention Acc | Faithfulness (LLM Judge) | Correctness (LLM Judge) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 (fixed-260) | `bm25` | 93 | 100.0% | 98.6% | 0.948 | 87.2% | 100.0% | 100.0% | 100.0% | 100.0% | 63.7% |
| BM25 (heading-700) | `bm25` | 62 | 100.0% | 98.6% | 1.000 | 97.6% | 100.0% | 100.0% | 100.0% | 100.0% | 99.2% |
| Dense (heading-700) | `dense_gemini` | 62 | 100.0% | 98.6% | 0.951 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 95.2% |
| Hybrid RRF (heading-700) | `hybrid_rrf` | 62 | 100.0% | 98.6% | 1.000 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.2% |
| Hybrid RRF + Version Boost (heading-700) | `hybrid_rrf_versioned` | 62 | 95.8% | 94.4% | 0.958 | 95.8% | 100.0% | 100.0% | 100.0% | 100.0% | 95.8% |

## Per-Category Breakdown (`Hybrid RRF + Version Boost (heading-700)`)

| Category | Cases | Hit@4 | Recall@4 | Evidence Hit@4 | Numeric Grounding | Faithfulness | Failure Tags Observed |
|---|---:|---:|---:|---:|---:|---:|---|
| `single_hop` | 10 | 90.0% | 90.0% | 90.0% | 100.0% | 100.0% | `false_abstention`, `retrieval_miss` |
| `lexical_synonym` | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none |
| `exact_identifier` | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none |
| `temporal_supersession` | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none |
| `chunk_boundary_exception` | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none |
| `multi_hop` | 3 | 100.0% | 88.9% | 100.0% | 100.0% | 100.0% | `partial_multihop_retrieval` |
| `unanswerable` | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none |
