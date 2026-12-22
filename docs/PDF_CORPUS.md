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

## Uploaded collection audit (22 December 2026)

The original collection has now been supplied as a private ZIP. The blueprint
said 35 PDFs; the archive contains **34 PDF members**, representing **32
byte-unique PDFs** and **9,675 physical pages across the unique files**. Two
extra members are exact duplicates. Different encodings/editions of the same
title may still exist; the audit does not count those as byte-identical.

All 32 unique files have readable PDF metadata and are not encrypted. SHA-256
hashes, filenames, physical page counts and conservative rights decisions are
recorded in `rag/phase3_upload_audit.json`. Frontmatter was inspected, not
every page of the held books. The assessment is an ingestion gate, not a
determination of legal rights.

| Decision | Unique PDFs |
|---|---:|
| Selected pages approved for private evaluation | 1 |
| Explicit reproduction/permission restrictions | 12 |
| Noncommercial license | 7 |
| Edition/license conflict or unclear underlying rights | 3 |
| No sufficient reuse permission established | 9 |
| Total | 32 |

The approved uploaded book is *Entrepreneurial Strategy: Starting, Managing,
and Scaling New Ventures* (Dean A. Shepherd and Holger Patzelt, Palgrave
Macmillan, 2021, [DOI and publisher](https://doi.org/10.1007/978-3-030-78935-0)).
The exact supplied copy has a [CC BY 4.0 notice](https://creativecommons.org/licenses/by/4.0/);
the publisher confirms open access and the chapter rights. Select body pages
discuss opportunity recognition, lean startup, customer validation, business
model iteration, management and scaling. Illustration pages, reference lists,
and direct interview sections are excluded. Text is extracted and whitespace
normalized; original authors and source must be attributed. Do not treat
research concepts or examples as company-specific predictions.

The 2018 OpenStax *Introduction to Business* PDF has an in-file CC BY notice
but [current publisher licensing information](https://help.openstax.org/s/article/Licensing-information-of-OpenStax-textbooks)
describes a noncommercial license. We conservatively hold this edition for
permission/AI-use clarification rather than claiming the old license is void.
The [Global Business Strategy publisher page](https://www.opentextbooks.org.hk/node/39712)
licenses the selection and arrangement under CC BY-SA; underlying text rights
need confirmation. Both copies are held. Other unverified and noncommercial
publications remain outside product and training data.

### Combined verified snapshot

| Metric | Combined corpus |
|---|---:|
| Distinct source publications | 6 |
| Approved pages across official and uploaded publications | 97 selected |
| Accepted readable pages | 96 |
| Extracted words | 31,403 |
| Compatibility chunks (180 words, overlap 30) | 248 |

One of the 73 selected uploaded pages (PDF page 37) failed character
validation and was excluded. The remaining 72 pages contribute 25,790
words. Combined sources include the prior 24 official pages. The combined
receipt independently verifies each accepted page's text hash, PDF hash,
license, provenance, scope and private flags. It also records that the
actual runtime loader rejects the review manifest.

To reproduce with the original ZIP and the five original official PDFs:

```bash
python -m pip install -r rag/pdf_requirements.txt
python rag/phase3_upload.py /private/biz_pilot_pdfs.zip /private/official_sources /private/combined
python -c "import sys; from pathlib import Path; sys.path.insert(0,'rag'); from phase3_snapshot import verify; from phase3_upload import COMBINED; print(verify(Path('/private/combined/review_corpus'), COMBINED))"
python -m unittest discover -s rag -p test_pdf_ingest.py
```

The archive verifier streams and verifies every reviewed ZIP member (including
held PDFs), rejects unexpected, unsafe, modified or oversized members, and
stages only the approved unique PDF. It never extracts held PDF text or writes
the original archive paths. Official sources are individually hash-checked.
The new combined registry and receipt are separate from the first official
snapshot. Raw PDFs, extracted pages, and any private indexes are not tracked in
Git. Phase 4 must separately approve evidence for runtime and external
providers and evaluate actual retrieval/citation quality. This is not an LLM
fine-tuning run, model benchmark or answer accuracy measurement.
