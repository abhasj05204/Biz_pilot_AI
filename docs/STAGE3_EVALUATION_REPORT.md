# Stage 3 measured public contract evaluation

Frozen Stage 2 PR #101 head `d6a9d4be780c3d5c1923a9067668b8f48c4e8a1d`; no changed BIB/F10/F02 fixture or expected labels. Machine report: `backend/evaluation/stage3/results/benchmark_comparison.json`. All figures measured offline against application code; no provider/model calls. Public tuning exposed, not independent model accuracy.

| Check | Before | After |
|---|---:|---:|
| Integrated BIB public contract | 665/800 (83.125%) | **787/800 (98.375%)** |
| Primary intent presence | 633/643 (98.44%) | **640/643 (99.53%)** |
| Numeric reference agreement | 67/177 | **177/177** |
| Numeric once ready | 67/67 | **177/177** |
| All numeric/tool ready | 99/209 | **209/209** |
| No result before confirmation | 209/209 | 209/209 |
| Clarification | 119/123 | 123/123 |
| Required fields | 101/104 | 104/104 |
| No fabricated calculation | 104/104 | 104/104 |
| Tool selection/arguments/execution | 32/32 each | 32/32 each |
| Historical conversation initial numeric | 65/65 | 65/65 |
| F10 frozen regression | 400/400 | 400/400 |
| Challenge | 32/32 | 32/32 |
| F02 | 114/114 | 114/114 |
| Backend test suite with migrated Postgres | 206 | 235 passing |

All 110 previous blocked numeric requests now pass: revenue 24/24; break-even 24/24; contribution 24/24; TAM 19/19; SAM 19/19. Zero public case regressions. 13 remaining failures: three complex intent-contract cases and ten RAG labeled-source misses (one no scoped guidance). RAG normalized Recall@5 metric remains measured from original labels at 90.77%; this stage does not tune labels or expand retrieval. No-RAG 732/800; no-memory 0/65 as deliberate ablations. 395 cases require subjective independent review; contract success is not advisory correctness.

Frontend production build succeeded. Initial local browser suite: 21 passed, 1 skipped, 2 failed; the Studio report transition was intercepted by the decorative wordmark overlay and the workflow cleanup directly called port 8000 while local API was on port 8020. A narrowly scoped non-blocking overlay fix preserves all three animations, adds independent provider/CSS timeout safeguards and a dedicated browser contract; affected Studio/workflow/loader tests are re-run with the correct 8000/8001 ports. Remote Browser CI must still pass on final head. Foundation CI, Browser, Retrieval Benchmark, LLM Dataset and LLM Scoring triggers explicitly support the stacked Stage 2 base; existing Phase 7 offline quality job also applies to backend changes. Remote CI recorded on the PR, not predeclared successful. Security/isolation/confirmation regression checks in backend passed; this is not a complete external penetration test.

Reproduce from repo root:
```sh
cd backend
python -m evaluation.bib1000.evaluate --output /tmp/stage3-eval --mode all --baseline-commit d6a9d4be780c3d5c1923a9067668b8f48c4e8a1d
python evaluation/stage3/compare.py --baseline evaluation/bib1000/results --after /tmp/stage3-eval --data evaluation/bib1000/data --output /tmp/compare.json
python evaluation/evaluate_f10.py --enforce --output /tmp/f10.json
python evaluation/evaluate_f10.py --fixture f10_challenge.json --output /tmp/challenge.json
python evaluation/evaluate_f02.py
```

**Acceptance:** engineering benchmark targets met; dataset and Stage 2 human acceptance gates not met. Draft only. No protected final evaluation, new training, model promotion, Stage 4, or merge.

## Stage 3B continuation
On the unchanged public benchmark, 799/800 (99.875%) vs 787/800; all 643/643 primary intents and 177/177 numeric references; 12 corrected and zero regressions. Normalized retrieval Recall@5 65/65, compared with prior 59/65. One labeled pricing source remains absent from top-three response evidence despite semantically relevant guidance; label unchanged. 395 answers need subjective review. See `backend/evaluation/stage3b/results/public_comparison.json` and [Stage 3B details](STAGE3B_DATASET_REFINEMENT.md). Raw models and protected holdout untouched.


## Stage 3C update
Stage 3C fresh public rerun 799/800; F10 400/400, challenge 32/32, intent 114/114, 243 PostgreSQL tests. Remaining RAG case expected source rank 4; actual top three relevant; no overfit runtime change. No raw LLM accuracy claim. 395 subjective public reviews pending.
