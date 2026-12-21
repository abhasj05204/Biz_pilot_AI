# Phase 3 — PDF review and extraction

## Snapshot status (21 December 2026)

The blueprint records 35 previously collected PDFs. Neither the original directory nor those files were available in this workspace or the Library. This milestone uses a replacement collection of official publications. It does not assert that any of the original 35 PDFs were processed. Upload them separately for review when available.

| Official source | PDF pages examined in inventory | Selected pages extracted | Intended contribution |
|---|---:|---:|---|
| SBA Small Business Resource Guide, 2026–2027 | 52 | 3 | Business plan structure and operating resources |
| SBA Startup Costs Worksheet | 1 | 1 | Cost categories and illustrative budgeting |
| SBA Sample Marketing Plan | 3 | 3 | Illustrative audience, channel, budget and performance review |
| NIST SP 1300 | 9 | 7 | Operational cybersecurity risk and continuity |
| FTC Protecting Personal Information | 36 | 10 | Data inventory, minimization, vendors and response |
| Total | 101 | 24 | 5,613 extracted words |

The original PDFs were SHA-256 hashed. The page allowlists exclude covers, directories, external resource lists, testimonials and material outside the selected topics. Extracted text is UTF-8 with Unicode and whitespace normalization. Tables and reading order are imperfect, especially the worksheet; use its categories only. No OCR was run. Exclude pages with short or invalid text and deduplicate matching normalized text. The approved selection generated 44 chunks with the current 180-word size and 30-word overlap in a private compatibility check. This is extraction validation, not retrieval quality evaluation.

## Rights and safe scope

The registry binds exact PDF URLs and hashes, publication title, author, rights URLs, page allowlists, rationale and geography. SBA and FTC government information is described by their policies as public domain in the United States with exceptions for contributed materials. NIST's technical-series policy grants worldwide reprint rights for eligible NIST employee works; acknowledge NIST and review any third-party contribution. Keep only reviewed text and attribution. Foreign rights and commercial downstream permission for every page remain open. The older FTC document must not be treated as current legal or technical advice. SBA examples use fictional numbers and US programs. Never infer Indian demand, pricing or regulation from them.

Rights sources are the [SBA reproduction policy](https://www.sba.gov/about-sba/open-government/about-the-sba-gov-website/), [FTC copyright permission](https://www.ftc.gov/policy-notices/website-policy) and [NIST technical publication licensing](https://www.nist.gov/director/copyright-fair-use-and-licensing-statements-srd-data-and-software).

- All 24 pages are approved for **private, offline evaluation** only. The manifest is explicitly marked private and the runtime loader rejects it.
- No pages are approved for production, LLM fine-tuning, or external inference.
- The 16 original project notes remain the active corpus. Phase 4 will expand evidence and assess retrieval with stronger source coverage.
- The separately reviewed NIST text can pass the commercial license category, but the output remains a private evaluation manifest. PDF format and publisher identity alone never establish permission.
- Never commit raw PDFs, full extracted text or private indexes. The public registry and receipt contain metadata only.

## Reproduce

From repository root, using Python 3.11 or newer, install `rag/pdf_requirements.txt`. Choose an unused private directory outside the checkout.

```powershell
python -m pip install -r rag/pdf_requirements.txt
python rag/phase3_snapshot.py ../bizpilot-pdf-review --fetch
python rag/phase3_snapshot.py ../bizpilot-pdf-review/review_corpus
python -m unittest discover -s rag -p test_pdf_ingest.py
```

The downloader refuses files that differ from the reviewed hash. The registry does not authorize new versions. The receipt records the actual snapshot used. The hash of each extracted text file is separate from the source PDF hash.

For another PDF batch, first inventory using `python rag/pdf_ingest.py --inventory --source-dir ../private-pdfs` and complete the example registry with source rights, exact hash, scope and approved page numbers. Then run the ingestion tool with explicit registry, source directory, output and mode. The review mode permits US government public-domain material for local evaluation; commercial and academic modes restrict license categories. All manifests remain private evaluation artifacts until a later explicit release process. Do not activate a review corpus in production.

The independent snapshot verifier checks exact text hashes, page membership, source metadata, audit counts and private flags. No facts are certified by successful extraction.
