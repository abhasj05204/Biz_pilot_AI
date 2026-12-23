# Sources and use permissions

Collected 23 December 2026. Counts refer to the delivered snapshot; refreshes may change them.

- World Bank, World Development Indicators, source 2, 43 indicators. API documentation: https://datahelpdesk.worldbank.org/knowledgebase/articles/898581-api-basic-call-structures ; terms: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets . The default CC BY 4.0 policy does not override third-party rights. Individual provider and definition metadata are retained. Private study and review only until third-party rights are cleared. No imputation or forecast rows.
- SEC, EDGAR Company Facts, https://www.sec.gov/search-filings/edgar-application-programming-interfaces . Selected factual annual 10-K/20-F facts, reporting units, accession numbers and fiscal dates; original API responses are private research snapshots. Not investment recommendations. No inferred ratios or FX conversions. Data can be revised. Selection prioritizes canonical tags, then filing dates; do not use for point-in-time backtests.
- Ministry of MSME, Annual Report 2024-25, Table 2.1, printed pp 28-29. https://www.msme.gov.in/sites/default/files/MSME-ANNUAL-REPORT-2024-25-ENGLISH.pdf#page=34 . Direct PDF endpoint returned an error in the execution environment; the full table was retrieved from the indexed official PDF, transcribed and reconciled to published totals. Lakshadweep medium dash is zero by reconciliation.
- RBI, Table 40, 31 July 2026 release, https://rbi.org.in/scriptS/PublicationsView.aspx?id=23865 . Effective dates and non-dash rates only, no rate carry-forward.
- DPIIT, parliamentary response, December 2, 2025, https://www.pib.gov.in/PressReleasePage.aspx?PRID=2197662&lang=2&reg=48 . Closure snapshot and programme-specific funding flows. Neither approval nor closure status is a prediction. Dashes excluded rather than treated as zero. 2025 flow window is explicitly partial.
- Original 171 observations: ASUSE, HCES, NPCI, Startup India. These are preserved unchanged.
- Eight original case summaries based on filings/company announcements and NCLT document. Fact/lesson/limit distinct. Do not infer causal conclusions from these cases.

## Licensed research tables 

All four UCI datasets are CC BY 4.0 as listed on their source pages. Original attribution and transformations are retained below. https://creativecommons.org/licenses/by/4.0/

| Dataset | Attribution | Identifier | Scope | Change |
|---|---|---|---|---|
| Online Retail | Chen, D. (2015) | https://doi.org/10.24432/C5BW33 | One UK retailer, Dec 2010 to Dec 2011 | Customer ID and descriptions removed from processed output; null required fields and negative prices excluded; cancellation and sale flags, derived signed line values. Original repeated lines retained. |
| Bank Marketing | Moro, S., Rita, P., & Cortez, P. (2014) | https://doi.org/10.24432/C5K306 | Portuguese bank telephone campaigns, historical | bank-full only, original sample; do not combine alternative overlapping versions. Unknown categories preserved. Duration unavailable before call and must be excluded for pre-call prediction. |
| Online Shoppers Purchasing Intention | Sakar, C. & Kastro, Y. (2018) | https://doi.org/10.24432/C5F88Q | Historic web sessions, not a representative Indian market | Preserved as supplied; repeated feature tuples can be different sessions. PageValues and end-of-session signals require leakage review for intended prediction horizon. |
| Wholesale Customers | Cardoso, M. (2013) | https://doi.org/10.24432/C5030X | Historical wholesale client spending in Portugal | Original columns, no inferred firm identity or geography. |

These sample datasets are separate from the quantitative evidence store. Keep raw files privately. Do not copy rows to LLM prompts, assume India representativeness, or train a model before defining tasks, splits and leakage checks.
