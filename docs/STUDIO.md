# Founder studio | 21 December 2026

## Delivery and gap matrix

Integration base was develop at 1830fddd081f8ba441ff44e69e875495aa3e589c. PR 56 was open at e904cd5b67f767ed6098a2ecc5f3cce59818f2fe during inspection. This work does not merge the pilot or load its weights.

| Scope | Implemented and checked | Remaining validation |
|---|---|---|
| F01 idea | Editable brief, provisional local analysis, validation questions, opt-in provider with tool inputs | Real provider and ambiguous founder cases. Local rules cover a few sectors and cannot interpret arbitrary constraints |
| F02 models | Five transparent candidates, deterministic scores, trade-offs and model choice | Independent founder judgments and supervised labels |
| F03 pricing | Editable price and costs, contribution and quote experiment | Validate actual willingness to pay and model-specific ranges |
| F04 projections | Decimal engine, three starting demand factors, break-even, shortfall, 12 rows, annual totals, cash chart | No late payments, taxes or inventory timing. JS display rounds very large amounts |
| F05 risks | Five local categories, mitigations and unknown ratings | Local regulatory and human review |
| F06 audience | Segment hypotheses, validation methods and editable context | Interview validation and sector breadth |
| F07 launch | Staged pilot, proposed owner, metrics and conditional expansion | Provider output usefulness and real-world review |
| F08 business plan | Integrated report, explicit fallback, account snapshots, search current page and delete | Independent factual audit and server-attested provenance |
| F09 comparison | Model scores, trade-offs and scenario chart | Costs must be re-entered if changing the unit of sale |
| F10 PDF | ReportLab export with model, finance and excerpts, inspected five-page meal example | Multilingual fonts and extreme layout testing |
| Infrastructure | Local PostgreSQL, three Alembic revisions, account boundaries, new Compose web service | Docker runtime, recovery and verification flows, independent security assessment, restore exercise, public hosting and sign-off |

## Request path and trust boundaries

React sends the validated form to POST /api/v1/studio. The server checks account mode, computes the five rankings and scenarios, retrieves passages and optionally asks the existing provider for interpretation. The provider cannot invoke arbitrary tools. Unknown citations, missing risk categories or digits in the qualitative narrative trigger a local draft. This conservative guard can reject good prose and cannot detect invented facts written in words. A citation ID check does not entail support. Related notes in local mode are reading suggestions. Only provider mode does retrieval-augmented generation.

POST /api/v1/saved-plans and /plans/pdf under the same prefix reconstruct rankings, scenarios and totals. Narrative and evidence remain client supplied at this compatibility boundary. Do not treat exported drafts as verified reports. Scenario fields are additive JSON with defaults for old snapshots. Existing SQL tables are unchanged. No durable job queue or external training service runs in the API.

## Experiment record

- The owner blueprint reports an initial Qwen QLoRA run with zero exact answers out of 60 both before and after tuning. Original strict-schema counts fell from 36 to 30. Reject the adapter. Raw predictions were unavailable for rescoring. In the revised scorer JSON syntax, schema including nullable break-even, exact fields and numeric matches are separate. Numerical equality permits decimal equivalents. It does not evaluate economic plausibility.
- Reconstructed 2,500 synthetic labels from prompts without discrepancies. There were 87, 8 and 12 nonpositive margins in 661, 83 and 67 break-even prompts across train, validation and test respectively. Shared prompt patterns limit generalization.
- The new synthetic routing fixtures have 32 training candidates, 16 validation and 16 test examples across eight task types. Each business belongs to one split. Shared templates and policy labels require independent review. No training authorization, GPU run or model-quality claim accompanies them. Compare held-out argument correctness, abstention and human usefulness before considering further tuning.
- Two candidate Wikidata pages returned 8,532 distinct records after deduplication. The endpoint can reorder rows and repeat records. Filtering by mapping and text quality left 1,087 companies in seven classes. Three-fold grouped validation macro-F1 was 0.7284 for logistic regression and 0.7309 for the linear SVM. The SVM trained on 869 examples scored 0.7555 macro-F1 and 0.7523 accuracy on 218 held-out companies. Startup transfer on 28 authored cases was 0.5632 macro-F1 and 17/28 correct. Each startup class had only four cases. Reject for serving. Results, hashes and source metadata are in ml/results/studio. Raw descriptions and model files are excluded. The repository records Wikidata as CC0, with commercial review still pending.
- The 16 original internal reference notes have normalized SHA-256 hashes and no training approval. Lexical source recall at 1, 3 and 5 was 26.7%, 40.0% and 46.7% on 15 authored queries. MRR at 5 was 0.336. See rag/evaluation/studio-k*.json. These results concern retrieval alone. The notes cannot establish local demand. Re-evaluate dense and hybrid modes against this corpus and independently reviewed queries before changing the default.

## Reproduction from repository root

Use an isolated environment with backend dependencies and ml/requirements.txt. The acquisition command needs a new directory and internet access. Never load joblib files from untrusted sources.

```powershell
python -m unittest discover -s llm
python llm/audit_labels.py
python llm/tool_cases.py data/private/routing
python -m pytest ml
python ml/fetch_pages.py data/private/research
cd data/private/research
python ../../../ml/prepare_industry_labels.py raw.csv ../../../ml/industry_label_mapping.json clean.csv
python ../../../ml/train_industry.py clean.csv model
python ../../../ml/validate_startup.py model/industry.joblib clean.csv ../../../ml/evaluation/startup_cases.csv --trusted-local-model
cd ../../../backend
python -m app.evaluate_retrieval ../rag/knowledge/manifest.json ../rag/evaluation/topic_cases.json --k 5
```

## Verification and operations

Local verification used Python 3.12, PostgreSQL 16.2 and Chromium. 61 backend, 17 ML, 6 LLM utility, 8 PDF ingestion and 2 Playwright tests passed. A separate account-mode browser run exercised registration, sign-in, example selection, all result tabs, PDF download, save, reopen, deletion and logout. Checked layouts at 360, 768 and 1440 pixels. TypeScript and Vite production build passed. No live LLM request, GPU tuning, Docker execution, production deployment or third-party review was performed.

Before upgrading, back up the private database with pg_dump in custom format to protected storage. Verify pg_restore on a separate disposable database and compare account isolation and saved-plan counts. To roll back this additive change, stop writes, switch to the last verified application image and test a copy of the database before reconnecting. Preserve volumes. If provider quality degrades, remove the provider key and recreate the API container. Local scenario calculations remain available. The in-memory limits are per process and the proxy shares a client IP. Public release requires an approved host, TLS, secret rotation, distributed abuse controls, account recovery, data retention policy and security review.
