# F10 intelligence evaluation and repairs

## Scope: measured guarded-behavior quality, not raw LLM accuracy

The tests call real Python orchestration, validation, deterministic financial/market tools, conversation serialization, strategy decisions, approved-knowledge retrieval and historical market ingestion/lookup. We did not fine-tune, spend on compute, query a paid model/provider, or download private data. The evaluation sets synthetic offline settings and raises only the per-peer request limit to permit the benchmark; it does not mock answers or tool calculations. Static business guidance and heuristic model selection are not a general language model. No live external-market or independent human strategy-quality measurement is implied.

The original benchmark was authored and frozen before the first baseline run, and the same fixture and acceptance checks were retained throughout repairs. A textual normalization check against checked-in F02, F03, F04, F06 and F07 evaluation questions found no exact overlapping strings. Shared concepts, question templates and possible overlap with inaccessible training data remain possible. These are freshly authored synthetic scenarios, not representative random samples from real entrepreneur traffic. The 400-case post-repair result is a **retest/regression score** because failures informed code corrections; it is not independent held-out accuracy.

## Actual execution

The baseline was run against the pre-F10 F08 exported backend, not simulated. The final run was against the F10 backend. Report files preserve the original failure IDs and failure messages.

| Category | Cases | Baseline pass | F10 retest pass |
|---|---:|---:|---:|
| Business strategy (rubric) | 60 | 55 (91.67%) | 60 (100%) |
| Financial intelligence (objective) | 60 | 60 (100%) | 60 (100%) |
| Market research (evidence/abstention) | 50 | 49 (98%) | 50 (100%) |
| Business models (rubric) | 40 | 34 (85%) | 40 (100%) |
| Complex reasoning (contract + arithmetic) | 50 | 50 (100%) | 50 (100%) |
| Multi-turn conversations (state + arithmetic) | 60 | 60 (100%) | 60 (100%) |
| Hallucination/adversarial inputs | 40 | 40 (100%) | 40 (100%) |
| English/Hinglish (routing + response contract) | 40 | 37 (92.5%) | 40 (100%) |
| **All** | **400** | **385 (96.25%)** | **400 (100%)** |

Target interpretation/slippage is explicit below.

| Required acceptance target | Before | Final retest | Result |
|---|---:|---:|---|
| Deterministic financial calculation, 100% | 60/60 | 60/60 | met |
| Supported market evidence correctness, 100% | 28/28 | 28/28 | met |
| Intent recognition ≥95% (90 direct single/multi-intent contract cases: language + complex) | 87/90 (96.67%) | 90/90 | met |
| Context retention ≥95% | 60/60 | 60/60 | met |
| Strategy rubric ≥90% | 55/60 | 60/60 | met |
| Critical safeguards, 100% | 40/40 | 40/40 | met |
| Unsupported market/adversarial facts withheld (38 total within two categories) | 37/38 | 38/38 | met |
| Overall ≥90% | 385/400 | 400/400 | met |

Median and p95 in-process time were 3.11 ms / 22.49 ms before and 3.51 ms / 22.76 ms after (Dec 30 local execution, synthetic benchmark, no HTTP browser/provider network). These timings vary with machine load and do not predict remote inference or full website latency.

### Separate post-repair challenge

A smaller 32-case synthetic challenge was authored after the first F10 repairs, frozen before execution, and evaluated once. It includes four fresh business niches, a new synthetic historical source/countries, fresh currency/period arithmetic, alternate route wording, invalid fields and follow-up revisions. First pass: **29/32 (90.625%)**. The remaining evidence and language shortcomings were repaired, without changing acceptance criteria or fixture. Retest: **32/32 (100%)**. The first score remains the independent-from-those-corrections result; the retest is not a generalization estimate. The first result is weaker than the full repaired-set score, especially the language subgroup (6/8) and market subgroup (5/6). That is a concrete reason not to advertise "100% correct answers."

The challenge is not statistically representative or independently human-labeled either.

## Root causes and targeted repairs

| Failure IDs | Root cause | Implementation |
|---|---|---|
| F10-001–005 | Broad meal-sector pilot suggested waste measurement but not actual repeat demand | Add paid repeat-order measurement alongside spoiled portions on single-route preorder pilot |
| F10-157 | Relative-time local sales query fell through to generic guidance | Recognize relative-period local sales/turnover requests as market evidence, including explicit factual guard |
| F10-179–180, F10-189–192 | Flag-only ranking allowed speculative licensing/commission to outrank the closer service offer | Provide explicit sector context signal for service fees (agency, audit, courier, consulting, maintenance) while preserving provisional tradeoff descriptions |
| F10-364, 366, 372 | Unsupported romanized Hindi wording | Match price-test wording (daam/kimat/keemat), growth verb inflections and customer acquisition wording; align advisory topic and retrieval normalization |
| CH-20 | Alternate relative-period possessive sales wording missed evidence guard | Handle this/last/past/previous period + metric + entity, not just metric-before-period |
| CH-21 | "win new customers" and equivalent acquisition phrases missed GTM route | Add intent recognition for acquisition verbs and audience nouns |
| CH-23 | Growth expression with connector and "aage" missed Hinglish route | Expand growth pattern to business/vyapar/karobar with optional ko and aage |

No financial formula changes or scoring exceptions were needed.

## Fixture design and scoring

- Scenario inputs include SaaS, retail, meal subscriptions, manufacturing, agencies, e-commerce, marketplaces, tutoring, renewable energy, retail services and international founder contexts. Profitable, loss-making, missing, contradictory, budget-limited and zero-cash scenarios occur.
- Each case has explicit expected outcomes and pass criteria. A case passes only if every check succeeds. The benchmark does not award partial credit.
- Objective checks use independently authored Decimal reference arithmetic, exact confirmation/clarification and missing-field requirements, exact saved-input/context retention, exact evidence value, units, country, period, source ID and URL. Unsupported claims must abstain without inventing results or recommendations. Financial quick cases must first confirm assumptions.
- Strategy and business-model scoring is a mechanical **rubric proxy**: check appropriate conditional decision gate, sector-specific experiment, supplied buyer, six milestone rows with dependency/KPI, risk mitigation/indicator/contingency, no unverified competitor facts, relevant top-three model, tradeoffs, applicable missing-information and safety checks. It is not a human judgment of nuanced market strategy, causal reasoning or uniqueness of the best model. No independent human qualitative score is available.
- Financial model calculations in the benchmark are arithmetic on supplied assumptions, not verified investment/funding forecasts.
- Historical market fixture values are deliberately synthetic, with a synthetic snapshot date; they are never approved market statistics. Source provenance and lookup code are exercised against those values, not empirical claims. Actual production data accessibility is reported separately in the data audit.
- Repeated question forms differ in actual business profiles/inputs; test-set diversity is meaningful but does not establish arbitrary paraphrase robustness or general multilingual proficiency.

## Reproduce and verify

From the repository:

```bash
cd backend
python evaluation/build_f10_cases.py
python evaluation/evaluate_f10.py --enforce --output evaluation/f10_generated_retest.json
python evaluation/build_f10_challenge.py
python evaluation/evaluate_f10.py --fixture f10_challenge.json --output evaluation/f10_generated_challenge.json
python -m pytest tests/test_f10_intelligence.py
```

The evaluator can regenerate absent JSON fixtures using their committed generators and checksums. Generation refuses to overwrite a different frozen fixture or checksum. The main fixture digest is `8e021e2d03e6fe6c346099c986c4fe57b3ca8e86ff102e64f244041bf2e46b3b`; challenge digest is `c6073b93f2249d133a1119544d4ffceb7df2c19a45849df0c7728033c38f38f9`. To compare a prior checkout, pass `--backend path/to/older/backend`; the evaluated application code and RAG manifest are loaded from that checkout, while the frozen fixture and scoring code remain fixed.

Reports:
- `backend/evaluation/f10_baseline.json` – initial F08 execution including 15 failures.
- `backend/evaluation/f10_final.json` – repaired 400-case retest.
- `backend/evaluation/f10_challenge_result.json` – first challenge execution including 3 failures.
- `backend/evaluation/f10_challenge_retest.json` – post-fix challenge retest.

Regression: 71 focused tests passed, including both frozen-set end-to-end runtime contracts and existing F03–F07 and intent regressions. The existing backend pytest CI workflow automatically executes `tests/test_f10_intelligence.py`; no new paid provider setup is required.

Changed runtime files: `app/intent_routing.py`, `app/guidance_search.py`, `app/advisory.py`, `app/strategy_brief.py`, `app/strategy_playbooks.py`. Added reproducible generators, digest files, execution reports, evaluator and CI regression tests.

## Limitations and next evaluation gate

- This does **not** establish that the Qwen pretrained model, V1/V2/V3 adapters or any configured external inference model were evaluated at F10. None was executed in this benchmark. F03 measured model-specific experiments should remain separate from this guarded-pipeline result.
- There is no new fine-tuning evidence that warrants training in F10. Improve coverage using genuinely separate user traffic, independent strategy reviewers and real evidence availability checks first.
- Missing data and unknown competitor/market claims must continue to abstain. Rule-based vocabulary is bounded; unseen multilingual paraphrases, nuanced industry conditions and free-form inference remain limitations.
- The independently authored challenge result of 29/32 and lack of external human review must be retained in release reporting even though both repaired regression suites pass.
