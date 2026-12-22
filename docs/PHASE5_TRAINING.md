# Phase 5: empirical training checkpoint (22 December 2026)

## Data and split

Research acquisition returned 27,179 Wikidata business-typed company candidates (2,510 with India evidence) and 8,318 US Census industry write-ins. Native classification indexes are references, not observations. This checkpoint trains only on CC0 company descriptions: no US Census crosswalk, books, or previous Phase 2 data in the classifier. An explicit 13-category mapping is in `ml/phase5_taxonomy.json`. Five new categories extend the prior eight, so historical results are not directly comparable. The mapping is heuristic and not individual human annotation.

Filtered short/contact-like descriptions (10,610), unmapped or ambiguous industries (5,689), prior Phase 2 overlap (1,235), fictitious-like description (1), normalized duplicates (1,289), conflicting descriptions (287) and conflicting near-duplicate groups (4). These disjoint first-applicable exclusion counts plus 8,064 retained entities reconcile to 27,179. Labels are held out before fitting model transforms; normalization and char n-gram radius grouping (cosine similarity >= 0.92) are partition-only operations. Near duplicate grouping is a heuristic, not exhaustive proof against all paraphrases.

| Partition | All | India |
|---|---:|---:|
| Train | 4,838 | 542 |
| Validation | 1,613 | 180 |
| Test | 1,613 | 180 |

Company candidate data remains private, as do weights and detailed training receipts. No founder-provided private records are incorporated. Separate US Census data could be used later with a verified code-version crosswalk and source-aware evaluation.

## Classifier experiment

Word TF-IDF logistic regression, word+character TF-IDF linear SVM, word+character Complement Naive Bayes and majority baseline all fit actual training rows. Model selection score is 75% overall validation macro F1 and 25% India validation macro F1, fixed prior to evaluating the test set. Linear SVM selected; no refitting on validation or test.

| Test slice | Rows | Accuracy | Macro F1 |
|---|---:|---:|---:|
| All | 1,613 | 85.49% | 82.90% |
| India | 180 | 83.89% | 70.70% |
| International | 1,433 | 85.69% | 82.97% |
| No exact native industry label substring | 1,416 | 83.97% | 79.95% |
| Prior assistant-authored startup challenge | 28 | 67.86% | 67.66% |

Majority test accuracy 20.83%. The provisional macro-F1, gain, min-class-F1, and min-class-support gates pass overall. India per-class supports are small; the external challenge is only a convenience set of seven classes. No independent real-founder validation, out-of-distribution/abstention calibration, or strategy recommendation quality validation. Do not promote model to production. The existing inference system is unchanged.

## Actual CPU LLM LoRA pilot

CUDA was unavailable; use the pinned Apache-2.0 SmolLM2-135M-Instruct revision `12fd25f77366fa6b3b4b768ec3050bf629380bac`, bfloat16 CPU with frozen base and FP32 rank-8 LoRA weights on q/v projections of final eight layers (122,880 trainable parameters). This is not the planned Qwen2.5-1.5B QLoRA run. It is a small mixed-task language modeling plus supervised industry classification experiment, not training on all books nor strategy instruction tuning.

New private training receipt explicitly allows selected previously inspected author-prose pages of **Dean A. Shepherd and Holger Patzelt, Entrepreneurial Strategy: Starting, Managing, and Scaling New Ventures (2021), Palgrave Macmillan**, DOI https://doi.org/10.1007/978-3-030-78935-0, licensed CC BY 4.0 https://creativecommons.org/licenses/by/4.0/. Text was normalized, tokenized and sampled. No third-party figures, interviews or reference pages; no implicit change to original RAG manifests. Other books remain held for rights review. Source authors do not endorse BizPilot. All company examples come from the real CC0 Wikidata company splits, not assistant-generated examples.

72 selected book pages partitioned into disjoint blocks of 6 pages: 48 train, 12 validation, 12 test. At most two non-overlapping 128-token windows sampled per training page, one per evaluation page. 96 train book blocks, 78 industry instruction examples (26 India); 12 book blocks and 26 company examples in each validation/test partition (13 India each). Industry instructions are derived from real descriptions and mapped labels, not observed founder advice. No raw pages or row-level predictions in public repo.

2 epochs / 88 optimizer updates, LR 3e-4, batch 4. Mean validation book/company loss selected best epoch 2 of 2. The small cap was chosen for CPU pilot; not proof it is optimal. Test only after checkpoint selection.

| Metric | Frozen base | Adapter |
|---|---:|---:|
| Held-out book perplexity | 47.38 | 46.31 |
| Held-out company response token perplexity | 3.70 | 1.54 |
| Strict exact industry generation (26 cases) | 2/26 (7.69%) | 10/26 (38.46%) |
| India exact generation (13 cases) | 1/13 | 5/13 |

Token perplexity improvement is not factual correctness. The generation result remains weak despite learning; no general strategy-answer accuracy or financial advice accuracy has been measured. Do not deploy this model. The existing deterministic finance engine and RAG-backed provider remain unchanged. Planned full GPU QLoRA and broader held-out business reasoning/grounding evaluation remain pending.

## Reproduce

The research archive and private reviewed Phase 3 corpus are prerequisites. All outputs below must be private, outside tracked repo. Do not load an untrusted joblib artifact. Aggregate metrics are checked in.

```bash
python -m pip install -r ml/requirements.txt
python ml/phase5_train.py /private/phase5_research/prepared /private/phase5_industry

# Separate CPU environment, Python 3.12:
python -m pip install torch==2.8.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r llm/requirements-phase5-cpu.txt
python llm/fetch_phase5_base.py /private/phase5_base
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python llm/phase5_cpu_lora.py \
  /private/phase5_base /private/phase5_industry /private/phase3/combined/review_corpus \
  /private/phase5_llm --epochs 2
```

For local experimental inference, instantiate the exact pinned base with AutoModelForCausalLM, call `inject(model)` then `restore(modules, adapter_path)` from phase5_cpu_lora.py, and use the matching tokenizer. This private safetensors state uses the provided custom adapter key layout; it is not directly a PEFT/Hugging Face adapter package. The base is not changed or redistributed. Runtime provider selection intentionally remains unchanged.
