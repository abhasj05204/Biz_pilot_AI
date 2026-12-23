# Business data collection snapshot

This directory owns acquisition and validation for the research data intake. Current private snapshot is delivered separately. GitHub holds code, factual public table extracts, case notes and checks only. Raw snapshots and customer-level research tables do not enter GitHub. No production deployment, model promotion or training occurs here.

## Reproduce

Python 3.11+ recommended. Install pandas and openpyxl in a separate environment. Direct-source downloads require internet access; no API keys or paid services are used.

```sh
python -m pip install 'pandas>=2.2,<3' 'openpyxl>=3.1,<4'
python data_collection/fetch.py /private/raw
python data_collection/normalize.py /private/raw /private/output
python -m unittest discover -s data_collection -p 'test_*.py'
python data_collection/lookup.py /private/output/evidence.sqlite msme_udyam 2024-12-31 "Madhya Pradesh" all "registrations including informal micro enterprises on UAP"
```

Retain raw snapshots and receipts. Use an empty output directory when comparing snapshots. Freeze hashes and use trusted archives. The MSME PDF fetch can fail; source-referenced transcribed tables are shipped in official_tables.json. The table groups store common provenance once without losing fields. The source receipt lists machine-downloadable inputs; source table provenance lives in the individual facts. The WDI collector omits null and forecast values, reporting missingness by indicator. If a source is unavailable, coverage explicitly lists it. The four UCI sources are required for the complete build.

## Outputs

- observations.jsonl.gz, evidence.sqlite — exact scoped observation store with dates, scope, source and units. Lookup refuses missing scope; it does not approximate city demand. WDI metric labels and definition metadata specify units when blank in the API.
- wdi_sources.json — indicator definitions, publisher metadata and data terms.
- bank_marketing.csv.gz, shoppers.csv.gz, wholesale.csv.gz, retail_lines.csv.gz — research tables.
- retail_monthly.csv — 314 country-month aggregates in this snapshot; signed invoice-line value includes returns/adjustments, not accounting revenue.
- cases.json — dated, documented examples, separate facts from analyst lessons.
- quality.json, source_receipt.json — exact counts, nulls, repeated records, raw source hashes and coverage.

See sources.md for attribution and permitted-use notes. Historical macro series are not present-day commercial facts. A market range or individual business estimate requires additional local and sector evidence. These are research inputs for the next RAG stage, not an independent evaluation dataset.
