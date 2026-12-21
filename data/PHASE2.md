# Phase 2 | Business data snapshot

21 December 2026. Five separate tables support exploratory work in BizPilot. They have different units, populations and dates. Never combine them into one training set or count the rows as founders. Keep the tables and any raw inputs outside Git. The public receipt contains source locations, retrieval timestamps, data and metadata hashes, attribution, transformations and quality counts.

| Table | Grain and coverage | Safe interpretation |
|---|---|---|
| retail.csv | 1,044,848 retained lines from 53,628 invoice keys, December 2009 through December 2011 | UK retailer. Compare basket structure, cancellations and seasonality. The price is in GBP. Do not infer Indian prices or unique customers. |
| campaigns.csv | 45,211 Portuguese bank campaign records | Aggregate contact history only. The y field records deposit subscription. No per-customer scoring. |
| sessions.csv | 12,330 sessions on one shopping site | Revenue is a purchase flag, not an amount. Compare visit types and traffic sources descriptively. |
| companies.jsonl | 8,532 company and industry records across 6,972 Wikidata entities | Reuses the earlier two-page acquisition. Entities can have several labels. Split by entity and group duplicate descriptions before modeling. |
| india.csv | 246 published values and 14 missing slots over 2000–2025 | Ten national series including registrations and business density. No market sizing for a city, sector or specific startup. |

## Quality decisions

- Matched 22,523 lines repeated between the two retail sheets by all original fields and occurrence count. Never discard repeats within one sheet by default. Negative quantities, nonpositive prices and cancellations are separate flags that may overlap. Investigate adjustments before computing gross or net sales. Removed descriptions, customer IDs, transaction time and original invoice IDs. The replacement order key is local to this file.
- Selected bank-full alone, excluding overlapping variants and samples. Removed call duration, demographic and financial fields. Unknown contact and prior outcome categories are preserved. Shopper PageValues and behavior totals are excluded. The 125 repeated full session rows may represent different sessions, so preserve them and group before splitting.
- Processed two 5,000-row Wikidata pages. Removed 1,468 exact repeats. No guarantee of complete or stable pagination. Follow the raw page hashes in the receipt.
- Kept blanks for unavailable registration and density observations. The ten series use World Development Indicators source 2. Each source organization, unit, release date and indicator link appears in the receipt.

## Rights and boundaries

UCI datasets and each selected World Bank series display CC BY 4.0. Preserve the supplied credits, links and changes. Retain World Bank additional terms and upstream source credits. No publisher endorsement is implied. Wikidata structured facts use CC0. No private business ideas, publisher PDFs or sources marked blocked or hold are included. Dataset licenses do not resolve privacy, downstream processing or all third-party rights. Commercial release, training, external model upload and RAG ingestion are off pending separate review. This is an automated source check.

## Verification and refresh

Use Python 3.11 or newer with openpyxl 3.1.5. Extract the private ZIP into a separate directory. Run the following from the project root, replacing the example paths as needed.

```powershell
python -m pip install openpyxl==3.1.5
python -m unittest discover -s data
python data/verify_phase2.py ../BizPilot_Phase2_Data
```

For a fresh acquisition run `python data/phase2.py ../bizpilot-new-snapshot` with a new directory. This downloads the UCI archives, indicator data and metadata and two Wikidata pages. It writes raw inputs and tables separately. Do not commit either directory. The --prepared flag builds from already collected inputs under raw. Use a clean output directory for each run. The verifier checks this particular snapshot, so a different version must receive a separate review and receipt. No scheduled downloads, automatic training or runtime imports.
