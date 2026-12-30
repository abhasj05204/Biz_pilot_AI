# Stage 1 — intelligence, model, data and retrieval audit (2026-12-30)

**Baseline:** develop merge `5e749a1fbefd157f72f66fc3a1d11a0dd7657bf8` (PR #99). Repository-side audit complete; owner Drive verification remains open. This is an intelligence-quality workstream, not an assertion that F11/F12 or production release gates are closed. No runtime logic, adapter, dataset or checkpoint was modified; no training, paid inference or new external provider request.

## What actually serves a user

- `backend/app/intent_routes.py`, `conversation.py`, `advisory.py`, `calculators.py`, `strategy.py`, and `market_data.py` form the guarded route. Calculators use confirmed inputs; project history and evidence scope are checked. Local recommendation is the default (`use_ai=False`).
- A configured and explicitly requested provider can select one of two vetted suggestions, validated by schema, bounded retries, and local fallback. Studio can separately request structured plan narration with evidence and a schema. This is not direct unconstrained Qwen generation.
- Compose defaults to Groq URL and `openai/gpt-oss-120b` model identifier, but its API key defaults empty. No fine-tuned Qwen weights are mounted or loaded by default. The owner's actual local settings and provider access are not observable here; no live-provider results claimed. Market snapshot configuration is conditional and absent in ordinary Compose.
- Raw generation should not bypass deterministic tools, clarification, evidence or access safeguards.

## Fresh verification

Backend/application test source, test fixtures and runtime knowledge files were matched to GitHub blob hashes at the pinned baseline; the legacy retrieval fixture was retrieved at its exact hash before the final retrieval run. Tests executed in an isolated PostgreSQL database with migrations, without provider credentials. Aggregate evidence: [stage1_repository_audit.json](../backend/evaluation/stage1_repository_audit.json).

| Check | Actual result |
|---|---:|
| Full backend pytest | 197 passed, 0 failed, 1 dependency deprecation warning |
| F02 intent exact-set fixture | 114/114 |
| F10 repaired authored regression | 400/400 |
| F10 repaired challenge | 32/32 |
| Finance within F10 | 60/60 |
| Critical safeguards within F10 | 40/40 |
| Multi-turn within F10 | 60/60 |
| Actual checked-in notes | 28/28 hashes verified; 29 chunks, 2,685 words |
| Owner-reviewed development WDI snapshot present in prior private workspace | 73,611 observations; 217 economies, 7 annual series; 148/148 runtime checks passed (84 direct, 42 routed, 2 comparisons, 20 abstentions) |

The original F10 first-pass scores were 385/400 and 29/32; the above are retests after repairs. Neither those fixtures nor strategy-rule checks are independent human-judged answer quality. The WDI receipt's 42 raw checks were historical owner-run evidence, not another raw CSV comparison executed here. Exact market lookup is development-only and refuses unsupported claims; private snapshot is not present in the default Compose deployment.

### RAG finding requiring follow-up

| Cohort | Baseline lexical Recall@3 | Guarded normalized Recall@3 |
|---|---:|---:|
| F04 guidance (36 authored queries) | 86.57% | 91.20% |
| Earlier topic suite (15 labeled queries) | 26.67% | 53.33% |

F04 normalized Hit@3 36/36 (100%), MRR@3 0.9583; precision@3 46.30%. Legacy normalized MRR@3 0.3667; Recall@5 60%. These suites have different labels and metrics; the weak legacy result must not be concealed by the F04 score. A relevance miss does not prove a generated response is wrong, but it exposes a retrieval/ranking coverage gap. Review existing labels for valid alternative sources, add independently reviewed paraphrases and measure before changing ranking or corpus. CI's lexical benchmark currently reports metrics, not a quality threshold. No dense/hybrid embeddings were downloaded or rerun.

## Existing training and raw-model evaluation

All reported GPU results below are prior owner-run evidence, not new GPU runs. F03 actual JSON was read and the 220 generated responses' counts, token-limit rates and medians recomputed; advisory rubric and critical failures are the recorded F03 review (`F03_ADVISORY_RUBRIC.md`, `F03.md`). F03 used identical FP16 conditions, Tesla T4, pinned Qwen 2.5 1.5B Instruct.

| Candidate | Historical rubric pass (29 advisory prompts) | Mean /10 | Median generation seconds | Exact calculation calls (3) | Eligibility |
|---|---:|---:|---:|---:|---|
| Base | 10/29 (34.5%) | 6.79 | 7.55 | 0/3 | Reject raw |
| V1 | 13/29 (44.8%) | 7.10 | 2.67 | 0/3 | Reject raw |
| V2 | 14/29 (48.3%) | 7.10 | 4.62 | 0/3 | Reject raw |
| V3 | 18/29 (62.1%) | 7.59 | 4.59 | 0/3 | Reject raw |

V3 leads the small qualitative rubric but still invents inputs and makes calculation mistakes. V1/V2/V3 best-checkpoint history was 124/351/167; V3 stopping at 501/830 is consistent with early stopping after two worse validation epochs, not proof of a crash. Final artifact fingerprint and completion marker still need owner verification. Earlier six-case FP16 tool-oriented report: Base/V1/V2 3/6; V3 2/6. Earlier 60-case NF4 V3 tool regression: Base 59/60, V2 5/60, V3 30/60. Incompatible prompts, scoring and precision; do not average or rank across the runs.

Earlier receipts (different tasks, not equivalent to F03):
- SmolLM2 135M CPU LoRA industry/company classification 2/26 → 10/26 (174 training examples).
- Qwen 0.5B CPU LoRA industry 13/39 → 26/39; strategy rubric 0/24 → 6/24 (316 training examples).
- Qwen 1.5B Phase 6 GPU QLoRA industry 28/39 → 31/39; strategy rubric 0/24 → 7/24.
- Prior structured-action comparison on 75 development prompts: strict exact base 0/75, earlier adapter 1/75. Candidate adapter semantic exact 11/54 on review/contrast cohorts; none of 11 missing-input examples correctly chose clarification. Earlier warm-start round 1 → round 2 excluding familiar templates: 49/119 → 59/119; **0/21 missing-input** both rounds. These details are recorded in the Phase 7 docs and llm/results receipts. None are approved for raw serving.
- 300 candidate data rows across 30 groups; experimental 2,200-row SFT across 70 fictional families (2,000 train/100 val/100 test). These are templated synthetic labels, not 2,200 independent businesses. The private V3 dataset and split/overlap must be checked, not inferred from prior audit.

## Data audit and release boundaries

13 registry entries: 5 acquired for review, 6 hold, 1 blocked, 1 owner snapshot development-only. 0 approved for training in runtime manifest or registry; 12 of 28 runtime notes explicitly release-approved, 16 not explicitly approved. No automatic commercial, training or redistribution permission for books/PDFs or global data. Local WDI seven-indicator coverage is annual national-level only; no current competitor statistics, local market/ad spend or sector-size claims.

Prior owner-collected PDFs/books, WDI raw CSV, India and global country profiles, SEC/trade and other historical reports need a file-level inventory and rights review. Some are documented only from past receipts; no claim of direct access to current Drive.

## Owner step (CPU, no training)

Open `llm/BizPilot_Stage1_Audit.ipynb` on standard Colab CPU, mount the central Google Drive and Run all. It inventories files; checks known V1/V2/V3 safetensors header ranges, exact weight hashes against the F03 evaluated versions, config and checkpoint file presence, training reports and V3 completion marker; scans bounded recognized dataset JSON/JSONL for missing prompts, duplicates and normalized exact evaluation/split overlap. It records skipped files and emits a new timestamped aggregate JSON in evaluation_results. It never imports torch, loads pickle, starts a trainer, or edits prior artifacts. Notebook code parsed and audit synthetic fixture tested for valid/truncated weights, missing artifacts, mismatching expected hash, matching completion marker, duplicate/invalid rows, overlap and report export. Real Drive run remains pending. Hash and header checks are not proof of successful resume; unknown dataset formats are inventory-only.

## Decision and next acceptance

**Do not train V4 yet.** Freeze the existing benchmark and real Drive fingerprints first. Stage 2: independent evaluation (unseen factual/financial/strategy, realistic founder scenarios, Hinglish, contradictory/missing data, adversarial, project follow-ups), blindly scored held-out cohort, source relevance review and error taxonomy. Measure local guarded baseline and any authorized no-cost provider separately. Only train if a measurable failure is attributable to model behavior instead of routing, insufficient verified data, or tools; keep the independent final benchmark out of training. No production promotion until critical safety tests pass and generalization, evidence, latency and cost are measured. Stage 1 closes when the owner's Drive receipt is validated; Stage 2 has not started.

## Owner Drive receipt verified (2026-12-30)
Owner audit: 1,326 files, 4,074,068,033 bytes, all three V1–V3 adapter weights match F03 fingerprints and named base matches; earlier adapter configs omit revision, so original revision provenance is incomplete. V1/V2 completion markers absent, V3 marker present and digest matched. Checkpoints 3/3/4 with required optimizer, scheduler and RNG files present; resume not re-executed. Six adapter directories in inventory. 22 recognized datasets, 21 parsed, 19,727 rows, 16,299 rows after file-digest deduplication (not globally unique). Latest candidate train: 1,861 examples (800 tool, 1,055 advisory, six abstention), validation 300, test 420. Historical exact prompt overlap zero within audited recognized inputs; semantic overlap and unrecognized/private formats remain open. Receipt inspected locally, aggregate only; no private path, training data, or weights committed. Stage 1 closes for inventory scope; see [Stage 2](STAGE2_BIB1000.md) for fresh evaluation, pending independence and semantic gates. PR #100 merged and post-merge Foundation CI passed.
