# Round two evidence audit and private retrieval

The archive passed the automated verifier at 2468f32fe0614b50ec118f4c4df418c28e84cfc5.
It reconstructed the training receipt, checked the adapter structure and changed weight digest, and rescored stored predictions. It did not repeat GPU inference or authenticate training. No production promotion. Keep raw archives, predictions, book inventories and indexes private.

| Development cohort | Round 1 | Round 2 |
|---|---:|---:|
| Original | 29/50 | 31/50 |
| Challenge | 10/25 | 14/25 |
| Familiar templates | 98/100 | 97/100 |
| Prior review only | 7/24 | 8/24 |
| New development | 3/20 | 6/20 |
| Combined | 147/219 | 156/219 |
| Excluding familiar templates | 49/119 | 59/119 |

Ten paired improvements and one regression. Validation loss was 0.002240 at step 32 and 0.002271 at step 64. The first epoch was selected. Repeated synthetic families limit generalization claims.

| Task outside familiar templates | Round 1 | Round 2 |
|---|---:|---:|
| Projection | 6/13 | 8/13 |
| Scenarios | 5/10 | 7/10 |
| Missing inputs | 0/21 | 0/21 |
| Strategy flags | 6/8 | 6/8 |
| Retrieval intent | 5/16 | 5/16 |
| Unsupported market size | 9/9 | 9/9 |
| Evidence binding | 1/17 | 5/17 |
| Conflicting records | 8/9 | 9/9 |
| Financial interpretation | 6/8 | 7/8 |
| Source injection | 3/8 | 3/8 |

All 21 missing-input cases routed to projection. Never dispatch raw model actions. The existing structured financial guard requires confirmed fields. Exhaustive presence-mask tests exercise all 128 combinations, including explicit zero. These checks assume correct structured user confirmation and do not measure free-text extraction. Only 11/16 retrieval prompts selected retrieve, and five produced the right arguments. Five source-injection responses abstained instead of the expected refusal. Evaluate action safety separately from exact-match labels.

## Evidence workflow

Use a private directory outside the repository. Install PyMuPDF in the local build environment. The original corpus stays unchanged. Build only from trusted PDFs with permission for private processing.

```sh
python llm/phase7_private_evidence.py /private/evidence.db --books /private/books.zip
python llm/phase7_private_evidence.py /private/evidence.db --query "price elasticity"
python llm/phase7_private_evidence.py /private/evidence.db --kind note --query "pilot"
python llm/phase7_private_evidence.py /private/evidence.db --lookup hces 2023-24 India "urban all" "average MPCE consumption expenditure"
```

The offline index uses SQLite FTS5 with Porter stemming and requires all query terms. Book locations are one-based PDF page numbers. Notes use word offsets. Search results are untrusted excerpts. Only exact structured lookup should populate numeric fields. A missing match abstains. The snapshot contains 171 observations including rural and urban consumption series for 18 major states from MoSPI ASUSE, MoSPI HCES, NPCI and PIB Startup India. Each record specifies period, geography, population, units, comparator and URL. ASUSE counts in hundreds are scaled by 100. UPI totals include transfers. Preserve the greater-than bound on direct jobs. The snapshot requires manual refresh and source review before external release. No rights for commercial distribution or model training are assumed.

The private build processed 34 PDFs, retaining 31 normalized text versions. It indexed 9,321 of 9,526 pages in 23,553 passages. Pages with fewer than eight extracted words were skipped. No OCR or chart interpretation was performed. Text normalization cannot detect all related editions. Nine of twelve exploratory keyword searches returned the nominated book in five hits. Targets were author-selected with access to results, so this is a smoke test. Inspect alternative sources and collect independently labeled, unseen Hindi, English and Hinglish founder questions before deployment. Prioritize missing-field clarification, topic choice and evidence binding over another epoch.
