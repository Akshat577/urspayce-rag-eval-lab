# Failure Analysis: What Failed and Why (One-Page Postmortem)

**Scope & Evaluation Mode:** All findings below come directly from running `scripts/run_eval.py --provider gemini` (`gemini-3.5-flash-lite` for generation + claim-level NLI judging, `gemini-embedding-001` for dense retrieval) across 24 Meridian Workspace docs and 28 evaluation cases (`top_k=4`).

## 1. Document Hit-Rate Masks Chunk-Boundary Collapse (`fixed-260`: 100% Hit@4, 63.7% Correctness)
- **What failed:** `BM25 (fixed-260)` scored **100.0% `Hit@4`**, matching `BM25 (heading-700)` and `Hybrid RRF`. Yet **`Evidence Hit@4` dropped by 12.8 points (100.0% → 87.2%)** and **LLM Answer Correctness collapsed from `99.2%` to `63.7%`**.
- **Why:** Fixed 260-character windows severed headings, rules, and numbers mid-paragraph. On **8 of 24** answerable questions (`Q07`, `Q10`, `Q12`, `Q14`, `Q18`, `Q21`, `Q22`, `Q24`), `gemini-3.5-flash-lite` saw truncated fragments (literally replying *"The provided text cuts off..."*) and **abstained** rather than guessing. Faithfulness remained `100.0%`, but helpfulness collapsed — proving why retrieval `Hit@K` alone is a misleading KPI without `Evidence Hit@K` and `Correctness`. Switching to heading-aware chunks with prepended `[Title (version, effective_date) | Section]` context restored correctness to `99.2%`.

## 2. Global Version Boosting Broke Historical Lookups (`Q07` Regression: 100% → 95.8%)
- **What failed:** Adding a global `version_boost` (`1.12x` for `v3`, `0.92x` for `v2`) to `Hybrid RRF` caused our *only* retrieval miss (**`Hit@4` 100.0% → 95.8%**, **`Correctness` 99.2% → 95.8%**) by dropping `Q07` (*INC-2025-114 stale RBAC cache*).
- **Why:** `19_postmortem_2025_11_cache.md` is tagged `version: v2.1` because the incident occurred in November 2025. Globally penalizing `v2` pushed `INC-2025-114` out of top-4 behind `v3.0` docs sharing RBAC/incident terms, forcing a `false_abstention`. Meanwhile, unboosted `Hybrid RRF` already ranked `08_release_notes_v3#c01` at `#1` on `Q18` (whereas `Dense` alone ranked legacy `07_api_rate_limits_v2#c00` `#1`). **Fix:** Apply recency/version priors only within explicit `supersedes:` links, never globally across postmortems.

## 3. Rank Position & Strict Prompting Triggered False Abstention (`Dense` on `Q12`)
- **What failed:** `Dense (heading-700)` (`gemini-embedding-001`) achieved `100.0% Evidence Hit@4`, yet dropped to **`95.2%` Correctness** due to a `false_abstention` on `Q12` (*"How does Meridian quarantine sluggish webhook receivers?"*).
- **Why:** Dense retrieval ranked general `09_webhook_delivery_spec` chunks `#1` and `#2`, pushing the true answer (`20_postmortem_2026_02_webhooks#c02`, titled *"Corrective Actions"*) down to `#4` (`MRR@4 = 0.951` vs. `1.000` for `Hybrid RRF`). Because the document didn't use the word *"quarantine"*, the strict abstention prompt made the model hedge: *"Insufficient information... other than mentioning endpoints averaging >2.5s latency are routed to `tier-slow`."* **Fix:** Hybrid RRF promoted `#c02` higher, eliminating the hedge (`99.2%` correctness).

## 4. Multi-Hop Crowding & Citation Formatting (`Q23`, Comma-Separated Citations)
- **What failed:** `Recall@4` on `multi_hop` plateaued at **`88.9%`** across all `heading-700` retrievers because `Q23` (requiring 3 docs) pulled 2 chunks from `14_billing_overages` and crowded out `13_pricing_tiers` (2 TB base quota). Separately, our first live test revealed `gemini-3.5-flash-lite` naturally emits comma-separated citations (`[doc1#c01, doc2#c01]`), which initially scored `0%` under a single-ID regex before we generalized `extract_citations()`.
- **Fix:** Add per-document diversity capping (`max 1–2 chunks/doc` before top-K cutoff) or query decomposition for multi-hop queries.
