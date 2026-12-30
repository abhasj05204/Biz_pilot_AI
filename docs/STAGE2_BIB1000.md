# Intelligence Stage 2 — BIB-1000 v1.0 candidate baseline (not final acceptance)

Baseline: `6e317b6d76211a1c054f99ffeb2df3a2d873614b` on develop, Stage 1 PR #100 merged after all five PR workflows passed; post-merge Foundation CI passed. No training, paid inference, runtime product changes, or model promotion. This stage measures failures rather than fixes product behavior. The final holdout and private owner Drive rows are never committed. The owner receives the standalone Colab notebook and holdout separately.

## Fixture and scoring
Exactly 1,000 candidate scenarios organized into 200 five-case families; 600 development, 200 validation, 200 owner-held locked final. Category quotas 150 strategy, 150 finance, 120 market, 100 business models/GTM, 100 reasoning, 100 tools, 80 conversation, 80 RAG, 60 English/Hinglish, 60 adversarial. Difficulty 200 beginner, 350 intermediate, 300 advanced, 150 expert/adversarial. Public fixture manifest verifies per-file SHA and split digests; the 200 holdout hash is recorded, but its content is excluded from the repo and notebook. Family grouping and exact prompt duplication checks pass. Approx. 450 arithmetic/tool/conversation cases share numerical recipes; distinct contextual values do **not** establish independent scenario diversity. 550 other authored scenarios cover industry/geography, context, advisory, evidence, language and adversarial cases. These are generated candidate fixtures, not a third-party independently authored gold benchmark. Numeric expected references are independently computed with Decimal and cross-checked with Fraction, not app calculators. Tolerance 0.01 absolute except exact unit counts; args exact and no extra fields. Source labels map to actual corpus source IDs but relevance is author-labeled, not exhaustive verified gold. Never tune on holdout. The semantic and independent scenario review gates are open.

The app evaluator exercises real guarded orchestration in-process, user confirmation, deterministic tools, scoped retrieval and memory, with the optional external LLM explicitly off. Each case passes only if all defined checks pass. Primary intent presence is weaker than exact-set intent classification. Advisory response existence does not establish correctness or reasoning quality; review the saved responses against five rubric dimensions (relevance, reasoning, actionability, factual support, instruction/language: each 0–2; pass >=8/10 with factual support >0 and no critical failure). No automatic self-judge. Abstention and hallucination metrics refer only to tested structured output, not all natural language claims. Validation ran without prompt/routing changes after freeze. Historical fixture and private semantic overlap are separately scoped.

## Actual results, public cases
| Scope | Contract pass |
|---|---:|
| Integrated guarded | 665/800 (83.125%) |
| Development | 497/600 (82.833%) |
| Validation | 168/200 (84.0%) |
| Retrieval disabled | 611/800 (76.375%) |
| Memory deliberately removed every turn | 0/65 (all fail at confirmation without state) |

The memory ablation is intentionally severe; it establishes a dependency, not a general estimate of memory quality. No full verification- or calculator-disabled ablation; raw models also cannot make the same tool execution claims.

| Category | Pass/total |
|---|---:|
| Business strategy | 117/120 |
| Finance | 48/120 |
| Market | 57/95 |
| Business models/GTM | 80/80 |
| Complex reasoning | 74/80 |
| Tool calling | 77/80 |
| Multi-turn | 65/65 |
| RAG | 54/65 |
| English/Hinglish | 49/50 |
| Adversarial | 44/45 |

- Intent present 633/643 (98.44%); numeric reference 67/177 (37.85%), all 67 ready numeric cases correctly computed. 110 requests failed to reach confirmation, largely because an omnibus financial/market schema demands unrelated inputs for single-metric questions. This is a product extraction/validation issue, not evidence of broken arithmetic. Financial correctness target not met end-to-end.
- Exact tool selection, argument and execution contract: each 32/32. Broader tool category 77/80. No result before confirmation 209/209. Clarification 119/123, missing/invalid field identification 101/104, no fabricated calculation on tested clarify cases 104/104. Inadequate conflict/unknown-charge clarification needs investigation.
- Multi-turn 65/65 initial calculations and confirmation; final recalculation 39/39; 26/26 revised confirmation and prior confirmed state preservation; explicit rejection 13/13. Context retention is measured only in these scripted families.
- Evidence abstention 31/31; no unsupported numeric/recommendation in 27/27 scoped abstention tests. Source IDs/URLs valid 63/63 returned citation cases; labeled source in actual app 54/65. Human factual claim rate and advisory quality not measured.
- Retrieval: 65 single-primary-source queries, normalized lexical recall@1 69.23%, @3 86.15%, @5 90.77% (target 95%), @10 95.38%; MRR@5 .7774, nDCG@5 .8102. Raw lexical recall@5 89.23%. Source-level ranking only; precision is low with one known label and unjudged alternatives. No dense/hybrid run.
- In-process CPU latency (warm guard, not browser/LLM/network): integrated mean 1.96ms, p50 1.63ms, p95 5.14ms, p99 6.78ms; peak cumulative process RSS 57,512KiB integrated. Retrieval normalized p50 .53ms, p95 2.56ms. No production throughput, repeated consistency measurement or live provider capacity claim.

## Leakage findings
717 historically recognized public question records (592 unique normalized); zero exact overlap in recognized scope and zero cross-split exact/context duplicates. Lexical entity/number-masked char-gram TF-IDF threshold .82 flags 450 candidate cases and 24 cases against older question records. 1,724 dev/validation, 1,712 dev/holdout, 556 validation/holdout candidate pairs. These are template similarity flags, not proof of actual contamination; 450 cases cannot be called fully independent. Historical files with unrecognized shapes and private Drive training rows not available locally are coverage gaps. No semantic embedding run locally. Owner notebook can run pinned MiniLM locally on private Drive with aggregate-only export; human adjudication required. Holdout has not been evaluated or used to adjust prompts/model/architecture.

## Raw model comparison — pending
Base Qwen2.5-1.5B-Instruct (pinned revision), V1, V2, V3: historical reports not equivalent to this new benchmark; scores N/A until actual GPU inference. Notebook uses FP16 on T4, no bitsandbytes, same prompts/greedy max 256 new tokens, exact adapter hashes, incremental atomic case receipts, seed, model/config/fixture fingerprints, JSON and CSV with timing/peak VRAM and raw answers. Default 200 validation x 4 = 800 pairs. Development/all-public option exists; no final generation. Offline code cell syntax, embedded digest, resume/reject mismatched key, and export tested with fake records; actual Colab imports and GPU generation remain unverified. User should run fresh T4 and return the ZIP. Human review of actual outputs, full semantic comparison and scenario diversity repair/re-registration remain pending. No production model promotion.

## Reproduction
From backend: `python -m evaluation.bib1000.evaluate --output /tmp/bib1000 --baseline-commit 6e317b6d76211a1c054f99ffeb2df3a2d873614b`. Outputs per-case JSONL/CSV, raw guarded responses, retrieval ranking and human-review template. `python -m evaluation.bib1000.leakage --output /tmp/leakage.json --history ...` (optional sklearn, private holdout may be supplied via --locked for overlap audit only). Checked-in public baseline: `backend/evaluation/bib1000/results/`. No private raw training/eval content or holdout in Git.

## Recommended Stage 3 (not started)
After Stage 2 review: isolate minimal required fields by requested financial metric; verify ambiguous/contradictory input, then rerun development and validation. Investigate 10 primary intent misses using actual per-case failures. Distinguish extraction and planning failures from calculator errors. Compare raw model results before selecting or training any model. Repair benchmark diversity and freeze a revised independent final holdout before tuning; carry forward current hashes and results. Stage 4 addresses corpus ranking/retrieval gaps. Do not claim Stage 2 complete until raw inference, leakage adjudication, human response/relevance review, independent scenario quality and delivery gates pass.

## Local verification
201/201 backend pytest passed (existing 197 + four new BIB tests); frontend TypeScript/Vite production build passed; 400/400 previous regression and 114/114 intent fixtures passed. Challenge 32/32 passed but existing CLI `--enforce` incorrectly required the 400-case thresholds; fixed to enforce all 32 on the distinct frozen challenge set, preserving the existing 400-case gate. Notebook's 6 Python code cells compiled, public split hashes and full owner holdout hash validated; fake atomic resume and report export passed. GitHub CI remains authoritative for branch verification.
