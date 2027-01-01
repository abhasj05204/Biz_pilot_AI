# V4 dataset specification (candidate only)

Canonical original row: stable id, family, source_group, category, industry, region, language (en/hi/hinglish), difficulty, kind, provenance origin/license/evidence/review, ordered role messages and optional typed spec. JSON Schema `llm/stage3/candidate_schema.json`, exact reference and structural validation `quality.py`. Numeric/tool rows include explicit confirmation and validated labeled response. Advice/grounding scenarios explicitly hypothetical or conditional and require independent assessment. Educational metrics are not all production tools. Metadata records scenario context; doesn't assert real geographic facts.

Legacy envelope: source hash, source ID, source ordinal and stable row ID, private source path, full messages, original metadata, source split, provenance, typed spec when supplied. Per-row decision ledger separates rejected, merged_duplicate, quarantined, review_required and machine_validated. Raw recognized is not approved. Reviewers must verify original usage rights, claims and sources, input-to-label agreement, context/revisions and relevance. Exact duplicates preserve a representative and original IDs; near flags are adjudication requests. Confirmed contamination remains a release blocker. Independent review artifacts not yet received.

Original candidate quota (not training-approved):
| Category | Target | Local technical candidates |
|---|---:|---:|
| Strategy | 3000 | 19 |
| Financial | 3000 | 43 |
| Market sizing | 2000 | 22 |
| Business models | 1500 | 16 |
| GTM | 1500 | 16 |
| Reasoning | 2000 | 27 |
| Tool calling | 2000 | 25 |
| Conversation | 1500 | 21 |
| RAG | 1500 | 17 |
| Language | 1000 | 27 |
| Adversarial | 1000 | 18 |
| Total | 20000 | 251 |

Provisional grouped splits: offline 205/24/22; owner data-aware 207/23/21 (train/validation/test); no final acceptance or inference test split. Do not treat a local split as independent holdout. Source and family groups, related prompt components and template signals inform splitting; deterministic seed and file hashes recorded. Candidate files are saved in review_candidates/ with explicit status; training_approved/train.jsonl empty by design. Owner aggregate receipt verified; 4,425 legacy examples in review queue, 3,141 quarantined, 15,259 merged duplicate, 8,215 malformed. No legacy row independently adjudicated or approved; target must not be padded. Existing sources remain quarantined or review-only; do not add test or unknown split data to training.


## Stage 3C update
Stage 3C offline 536 provisional schema-valid originals (95 numeric, 20 structured tool); grouped splits 430/59/47; 285 new, 0 approved. Owner data-aware split may change after semantic screening. Actual eligible private corpus remains unknown. SFT export is explicitly provisional, no training-ready release.
