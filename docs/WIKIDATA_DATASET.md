# Candidate English industry dataset

Wikidata structured data is CC0: https://www.wikidata.org/wiki/Wikidata:Licensing
Query service: https://query.wikidata.org/

Run ml/wikidata_companies.rq in the query service and export CSV locally outside the repository. The bounded query is exploratory, not representative or guaranteed to finish. Review industry IDs and create a private JSON mapping from Q IDs to consistent industry labels. Run ml/prepare_wikidata.py RAW.csv MAPPING.json CLEAN.csv, then audit_dataset.py and review class coverage, direct label leakage, related companies and near duplicates before training. Company descriptions are short and often name their industry explicitly; performance may overestimate startup idea classification quality. No actual query execution or dataset approval yet.

RAG source review: https://www.opentextbooks.org.hk/tertiary-institutions/39712 lists Global_Business_Strategy_A_Systems_Approach_32510.pdf under collection-level CC BY-SA 4.0. MERLOT attributes the work to The Open University of Hong Kong: https://www.merlot.org/merlot/viewMaterial.htm?id=6050409. Verify individual content attribution and exclusions before ingestion or external provider transfer. No approval flag changed.
