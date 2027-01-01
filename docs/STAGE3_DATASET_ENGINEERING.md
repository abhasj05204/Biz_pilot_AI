# Stage 3 — Advanced dataset engineering and intelligence

**Draft implementation; do not merge or train V4.** Owner-authorized isolated work on `intelligence/stage3-dataset-engineering`, stacked on PR #101 frozen head `d6a9d4be780c3d5c1923a9067668b8f48c4e8a1d`. Develop verified at `6e317b6d76211a1c054f99ffeb2df3a2d873614b`. Independent Stage 2 sign-off remains pending.

## Implementation checklist

- [x] Verify frozen baseline and public-only case comparison.
- [x] Reuse existing deterministic finance/market calculators; implement explicit metric-specific inputs, shared scope, confirmation and extraction.
- [x] Preserve serialized project state backwards compatibility, complete typed tool schemas, report/snapshot restrictions, UI contract and project currency.
- [x] Regression tests for scoped quantities, reverse count/percentage labels, currency ranges, period normalization, yearly revenue/profit, contribution percent, missing inputs, rejects/revisions, multi-metric execution and stateless interface.
- [x] Review repository legacy dataset generator/audit, Phase 7 candidate/SFT reports, prior Qwen comparisons, Drive inventory receipt. Do not read protected held-out cases.
- [x] Generate diverse original candidate seed, validate schema, independent rational arithmetic, actual typed tool schemas, argument extraction, message sequence, exact/lexical overlap, source/family grouping, freeze manifests.
- [x] Implement CPU-first owner notebook, private per-file content-hash resume checkpoint, aggregate-only ZIP, optional embedding/tokenizer checks; locally test on synthetic fixture including protected path.
- [x] Rerun public benchmark, F02 and F10 suites; run complete backend and frontend build.
- [ ] Complete owner Drive row-level audit, true embedding-based semantic checks, tokenizer measurements, provenance adjudication and verified legacy consolidation.
- [ ] Reach validated diverse 20,000 example target (do not pad). Obtain independent review and locked evaluation acceptance.
- [ ] Verify all remote CI and stacked dependency sign-off, no merge before acceptance.

## Financial runtime

`backend/app/metric_calculations.py` attaches requirements to scoped intent requests: revenue=units+price; contribution=price+variable cost; break-even adds fixed cost; profit adds units; runway adds available cash; TAM=buyers+annual spend; SAM additionally needs serviceable share; SOM additionally needs capture share. Annual operating revenue/profit and contribution margin percentage are also explicit result variants. Standard operating amounts are monthly; yearly input counts and fixed expense normalize monthly and monthly spend normalizes annually. Non-whole counts, excessive decimal precision, conflicting currency/periods and unsupported units are not guessed. Currency retained in project; no FX conversion. The typed calculator endpoint and stateless legacy profit/complete-finance contract remain compatible (cash required on the latter). Explicit standalone scoped requests can calculate narrower fields. The legacy project full-finance output includes margin whenever all its actual inputs are present; partial results cannot populate full advanced finance or market report. No invented inputs. For shorthand TAM accompanied by downstream shares, require full market funnel rather than silently discard assumptions; unqualified market size retains full contract. Existing unit missing-field test now explicitly requests broad market size rather than TAM-only; frozen BIB/F10/F02 expectations untouched.

Assumptions persist per project with active metric scope. Requests return confirm only when complete; confirmation acts on stored values, not free-text instructions. Invalid, ambiguous or contradictory inputs block results. Reject retains previously confirmed compatible values; incomplete results cannot masquerade as complete strategy/market snapshot. Exact Decimal calculations use existing bounded Amount/Percent/Count contracts; no separate generative numerical path. Conceptual finance questions framed as explanations without computation route to guidance. Scope remains deterministic, not unrestricted natural-language understanding.

## Candidate dataset format and governance

Source: `llm/stage3/seed.py`. Schema: `candidate_schema.json`; reproducible gate: `quality.py`. Strict labels are checked against independent Fraction formulas plus actual Pydantic FinancialCall/MarketCall extraction in tests. Candidate messages are role-ordered, confirmation required for numeric/tool labels, source and family groups linked before deterministic splitting. Original responses are hypothetical or conditional; no invented citations, competitor revenues or market statistics. Structured tool labels request the existing tools, do not impersonate successful execution. Advanced educational numerics are formula examples, not newly implemented API tools. Subjective labels are structurally reviewed, not independently scored.

20,000 target distribution is retained from the master plan in manifest (all 11 categories). Current corpus is deliberately smaller, no automated training admission or volume padding. Distinguish **75 original technical candidates** from **0 training-approved examples**. 57/10/8 provisional train/validation/test candidate splits, all 75 schema/structural checks pass; 27 independent exact rational numeric checks and 4 actual typed tool/argument extraction checks. Remaining prose/conversation/uncertainty items require human review. Exact normalized primary prompts and numeric-erased templates checked across all candidates, public BIB and public F02/F10/challenge questions; TF-IDF character screening additionally run using local sklearn. Semantic embeddings and protected holdout acceptance pending. Historical sources never merged wholesale.

## Owner workflow

Download `llm/notebooks/BizPilot_Stage3_Dataset_Engineering.ipynb` and open in Colab with CPU runtime. Run all. Reads central folder `/content/drive/MyDrive/BizPilot_AI_Central`, saves only under `Stage3_Dataset_Audit_v1`, leaves originals untouched. Source-file hashes permit safe re-run; private checkpoint prompts remain on Drive. Legacy train/validation/test labels are screened only, not exported for training; protected final/holdout/BIB/Stage2 content is excluded. Size/format errors and raw knowledge tables remain explicit inventory limitations. Optional local CPU MiniLM (no hosted inference) and Qwen tokenizer downloads measure similarity and candidate token lengths; missing packages or failed downloads stay explicit. Owner should return only `BizPilot_Stage3_Results.zip` (aggregate and source-hash reports); candidate files and checkpoints remain private. No GPU, paid services, model weights, external API keys or V4 training.

No new task system, framework, production model or Stage 4 RAG work was introduced. See [audit](STAGE3_DATASET_AUDIT.md) and [evaluation](STAGE3_EVALUATION_REPORT.md).

**Owner receipt received (Dec 31):** see updated [dataset audit](STAGE3_DATASET_AUDIT.md). Both owner similarity screens completed; old data has substantial heuristic near-overlap flags and is quarantined, while the new 75 candidates show no such flags. The token-length counting bug is fixed; rerun only the candidate tokenizer measurement or corrected notebook, not the entire semantic audit. No new training approval or change to the original 20,000 target.

Stage 3B continuation: see [refinement and evaluation](STAGE3B_DATASET_REFINEMENT.md), [V4 dataset format](V4_DATASET_SPECIFICATION.md) and [V4 readiness](V4_TRAINING_READINESS.md). 251 original technical candidates, 0 training-approved; private full recovery and actual semantic/token measurements pending. New CPU notebook exports aggregate-only results.


## Stage 3C update
Stage 3C adds separately versioned private adjudication, 285 new original candidates and final provisional SFT/quality-review exports. See STAGE3C_FINAL_DATASET_PREPARATION.md. Owner execution/independent acceptance and 20k approved target remain blocked.
