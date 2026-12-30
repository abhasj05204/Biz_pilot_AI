# F10 — Data and evidence audit

Baseline: develop 9510c6f0320a2b82a12b0e72e4968ce70b040659. Scope is the locally accessible repository and owner-approved private snapshot. This is not a new data collection, training, licensing approval, or public release.

## Re-executed verification

Executed python evaluation/audit_f10_data.py --snapshot /private/market.sqlite3 from backend with the previously delivered **actual** owner WDI SQLite snapshot and its receipt. The script independently verifies local corpus digests, builds the runtime lexical index, checks source IDs and the registry, then uses the F04 verifier for snapshot integrity, receipt consistency, all-row numeric validation and HTTP route parity.

| Item | Observed |
|---|---:|
| Reviewed knowledge documents | 28 |
| Matching SHA-256 digests | 28/28 |
| Chunks | 29 |
| Words | 2,685 |
| Lexical probe queries | 5 |
| Hits carrying valid source IDs | 13 |
| Registered source candidates | 13 |
| Approved for training (registry) | 0 |
| Explicitly released registry entries | 0 |
| Knowledge manifest explicitly release-approved original syntheses | 12/28 |

Corpus review is not a new scientific relevance assessment. The five probes validate source reference plumbing, not completeness or claim entailment. The remaining 16 knowledge notes have commercial review pending. Previous F04 evaluated actual lexical relevance separately. Optional MiniLM/hybrid/vector flows still exist; model files were not reacquired for this audit.

The owner WDI snapshot hash matched its existing receipt, integrity/foreign-key checks passed, **all 73,611 observations** passed numeric and period validation, 217 economies and seven indicator series matched the receipt. Prior Colab raw-cell comparisons 42/42 and critical safety cases 10/10 are receipt results, **not raw CSV checks re-run here**. The local actual HTTP-router re-execution produced 84 direct fact checks, 42 routed fact checks, 2 same-year comparisons and 20 abstentions, all **148/148 passed**. Historical data stops at 2025; receipt access date 2026-12-28, not an observation publication date. The 26,643 missing source cells were not filled. Source URL, geography, year, units, deterministic evidence ID and hash are checked. No current local consumer-demand estimates, unsupported market sizes, or competitor facts were inferred.

## Data inventory and approval boundary

| Asset / registry state | Actual F10 status |
|---|---|
| Checked-in notes and original syntheses | 28 locally accessible and indexed; development use verified; review scope retained |
| WDI owner snapshot | Present, validated, actual routes exercised; default app remains fail-closed without its explicit local mount |
| 5 registered acquired-for-review sources | Wikidata, three UCI datasets, World Bank general candidate; not runtime facts/training/deployment |
| 6 held registry sources | India OGD, Enterprise Surveys, SEC, FinQA, ILO, Eurostat; held |
| 1 blocked source | OpenStax; no ingestion |
| 1 selected WDI registry entry | Owner verified; development-only approval |
| Private Drive corpora, PDFs, country profiles, broader data and Qwen adapters | Historical owner receipts describe collection; full Drive inaccessible here. Not independently re-enumerated or assumed deployed. |

No raw private snapshot, receipt, restricted source documents, or data values from the private snapshot were committed. All synthetic test data is labeled. No new source consent or training approval is inferred. F11 must review source-specific terms, owner access, external-provider restrictions, and the deployment artifact before enabling public evidence access.

## Reproduction

    cd backend
    python evaluation/audit_f10_data.py
    # only with local operator's reviewed copy + adjacent F04 receipt:
    python evaluation/audit_f10_data.py --snapshot /absolute/private/market.sqlite3
    python -m pytest tests/test_f10_data_audit.py tests/test_f04.py

No snapshot argument deliberately returns a "not provided" state rather than claiming live fact verification. See F04.md for the owner's optional Docker snapshot mount. Keep all raw files outside Git.
