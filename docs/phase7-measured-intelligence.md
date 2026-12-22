# Phase 7: measure the existing adapter before retraining

PR 64 merged the original 300 candidate cases and lexical development diagnostics.
This batch freezes the original 50 development prompts and adds 25 separately
written challenge prompts (including Hindi/English code-switching, decimals, zero
demand, opening deficit, missing inputs, misleading evidence, and privacy attacks).
They are intentionally **evaluation only**. They have no training approval. A
separate author/domain review is still necessary for a blind acceptance set.

## GPU comparison

Use the exact original verified phase-6 ZIP. SHA-256 is fixed in the runner; it
extracts only adapter configuration and safetensors from that archive, never
training arguments, tokenizer files, or pickles. The public base model is pinned
to the same revision as phase 6. The base and adapter run with one quantized model,
same tokenizer, greedy decoding, same prompts and no assistant-label leakage.
No weights are updated and no training data are sent to a model provider.

```sh
python llm/phase7_gpu_compare.py /path/to/BizPilot_Qwen_1.5B_GPU_Result.zip /path/to/phase7_model_comparison.json
```

Output includes raw responses to synthetic test prompts so the owner can check
annotations, plus per-task JSON syntax, envelope, argument contract, route,
strict exact match, and decimal-equivalent semantic exact match. Paired counts
show how often the prior adapter helps or regresses. This is narrow structured
action correctness, not general business reasoning accuracy. No GPU measurements
are available until the user runs this on CUDA.

## Retrieval comparison

Run lexical, dense and hybrid on the same reviewed corpus and same labeled
questions at k = 1, 3, and 5. Supply a local sentence transformer directory;
the application never downloads implicitly. Cosine and fusion scores are not
comparable calibration measures.

```sh
python llm/phase7_retrieval_compare.py --output /path/to/rag-comparison.json --local-model /path/to/local-embedding-model
```

Without --local-model only lexical runs. Measured lexical baseline:

| top k chunks | queries with relevant source | mean source precision |
|---|---:|---:|
| 1 | 18/20 | 0.900 |
| 3 | 20/20 | 0.433 |
| 5 | 20/20 | 0.265 |

All ten unsupported exact-fact prompts return positive lexical retrieval at
every k. Scores alone do not establish source scope or answerability. A smaller
context may reduce irrelevant evidence but this tiny development cohort is not a
reason to change production retrieval settings. Dense/hybrid quality remains
pending actual embeddings; fixture tests only exercise their plumbing.

## Training decision

Use generated error reports to select data coverage gaps, independently review
the labels, expand approved training candidates, and compare a new adapter on the
same development cases while retaining a fresh blind holdout. Never train on
either of these evaluation cohorts. Previous GPU weights and existing serving
provider are unchanged. No new adapter training or release approval in this PR.

## Verification

```sh
python -m unittest discover -s llm -p 'test_phase7_*.py' -v
```

23 offline tests passed in local Python, including all original finance contract
checks, adversarial score tests, and all-mode retrieval wiring with fake embeddings.
The original GPU result ZIP was separately hash-verified and only two verified
adapter files were extracted in a temporary directory, then removed.
