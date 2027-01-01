# Stage 3 dataset audit — observed results and outstanding private audit

## Existing data

Stage 1/2 owner receipt: 22 recognized candidate files, 19,727 recognized rows, 16,299 file-deduplicated rows and 5,737 unique normalized first prompts. V1/V2/V3 training artifacts and checkpoints remain preserved in Drive. These numbers are inventory, not good-label or training-approval counts. Prior public-overlap scan found no exact or >=.90 MiniLM flagged matches among its recognized prompts versus 800 public cases; bounded recognizer and no independent proof. Most recent candidate train file: 1,861 rows (800 tools, 1,055 strategy, 6 abstention). Need quality/rights review and stronger abstention representation. Private rows are not locally available.

Reproduced old `llm/generate_finance_dataset.py` with original seeds/splits: 2,500 rows, 2,500 unique normalized prompts, zero exact cross-split overlap, but only **3 numeric-erased prompt templates** (2,497 repeats). Original `audit_labels.py` independently checked all 2,500 formula labels; no label mismatch. These are useful synthetic arithmetic stress tests, not newly admitted diverse V4 examples. Phase 7 repository reports: candidate audit 300 rows /30 families and SFT report 2,200 rows (2,000/100/100 split; 70 families, repeated tasks). These reports are historical evidence only, do not sum counts across overlapping runs. Existing raw Qwen Base/V1/V2/V3 strict scores 11/115, 9/115, 17/115 and 17/115; no new raw inference performed, none promoted.

Public BIB diversity warning stays unchanged: 360 of 800 cases flagged in 72 template families. Final locked digest is preserved, not inspected or pushed. Scores on public development/validation are tuning-exposed contract scores, not independent accuracy.

## Dispositions

| Population | Rows | Disposition |
|---|---:|---|
| Existing recognized Drive inventory (prior receipt) | 19,727 | Owner-side fresh audit pending; no automatic admission |
| Old public synthetic arithmetic generator | 2,500 | Reproduced, exact numeric labels checked, template repetition; not imported |
| Original Stage 3 diverse seed | 75 | Technical candidate splits; independent review pending |
| Approved V4 dataset | 0 | Blocked, no training |

All 11 primary categories represented (financial 20; market sizing 6; strategy 5; models 4; GTM 4; reasoning 7; tools 7; conversation 5; RAG/evidence 5; language 6; adversarial 6). Target remains 20,000; 75/20,000 = 0.375% candidate-volume target. English/Hinglish and original synthetic industry/geography metadata frozen in manifest. Actual tokenizer lengths and sentence embeddings pending owner Colab; local word-count proxy is explicitly not token count. Exact and numeric-erased prompt overlap checked against 1,326 public BIB/F02/F10/challenge questions: zero detected; char TF-IDF threshold .90 yielded zero candidate-to-public/peer flags. Does not certify semantic independence.

## Reproducibility

```sh
python llm/stage3/quality.py --public backend/evaluation/bib1000/data --out /tmp/stage3-candidates
python llm/stage3/build_notebook.py
```

Portable schema and script validate metadata, use the existing guarded tool contract (checked separately against application Pydantic models), and confirm 27 numeric candidate labels with exact rational arithmetic. Candidate splits are hashed, grouped, checksummed and not training-approved. Audit-only scanner discovers size-bounded JSON/JSONL/CSV plus safe ZIP members, hashes source files and checks repeated/contradictory prompt labels, split overlap, unknown rights, malformed dialogue/tool labels and claim flags. Raw PDF, general knowledge tables, parquet, oversize and unrecognized data are not counted as SFT instances. Legacy numeric correctness/factual support and rights remain pending, not assumed; protected paths excluded before scanning. Hash-identified source reports and aggregate ZIP; raw prompt cache kept private. A local synthetic 4-pair fixture with cross-split duplicate and conflicting label correctly flagged them and produced identical results on resume. This fixture is only a smoke test, not a Drive data result.

Required next: owner notebook receipt, source-level review on private files, true semantic similarity adjudication, reference validation of legacy labels, correction/quarantine, quality-focused diversity expansion, and reviewer acceptance. Do not start V4 or Stage 4 on the current 75-candidate packet alone.


## Owner receipt (2026-12-31) — fresh Drive results

Owner submitted aggregate ZIP. ZIP CRC verified. Candidate manifest identical to owner report; all three split row counts and SHA-256 hashes match locally generated candidate files. Report contains 112 audited source entries (100 distinct SHA-256 values), 31,745 rows examined, 23,455 recognized pairs, 8,290 incomplete/unrecognized, 7,645 unique normalized first prompts and 15,810 duplicate prompt rows (67.41%). Template repetitions: 18,798; 1 contradictory answer-hash group. 4,320 known tool-schema checks passed (not proof of correct extraction/labels). 845 potential factual/quantitative claim flags. All 23,455 remain quarantined; zero approved. Source counts may include archives and duplicate copies; do not sum with prior receipts.

Owner lexical screen (.90) flags 392 unique prompt groups and 128 cross-split groups; MiniLM semantic screen (.90) flags 6,227 unique prompt groups, 1,068 cross-split groups and 12 public-near groups. These are heuristic review flags, not confirmed leakage or errors. Both checks completed without truncation. New 75 candidate prompts have no flagged near/exact overlaps or contradictory answer groups in either screen against 1,326 public questions or candidate peers. Independent review, legacy rights/label adjudication and 20k target remain pending. No protected holdout accessed per report.

The tokenizer output (min=median=max=2 for every row) is invalid: recent Transformers returns an encoding mapping and the original code counted mapping keys rather than input IDs. Fix explicitly extracts input_ids and validates the flat integer sequence; regression tests cover mappings, lists and invalid batches. Actual token lengths remain pending until the corrected check runs with the real Qwen tokenizer. Do not interpret previous over_1024=0 as verified. Prior head 012a238 had all six GitHub workflows pass.

Stage 3B now supplies private full-response recovery, exact full-context duplicate disposition, reviewer queues and reference proposals; see [Stage 3B](STAGE3B_DATASET_REFINEMENT.md). Previous 15,810 duplicate first-prompt rows are not assumed equivalent to merged full-dialogue duplicates. New owner execution required to measure actual recoveries and dispositions.


## Stage 3C update
Stage 3C uses Stage 3B owner receipt and cached full-response rows rather than repeating recovery. 4,425 review and 3,141 quarantine records scheduled for CPU objective checks; actual private run pending. Source integrity and row-level review evidence preserved.
