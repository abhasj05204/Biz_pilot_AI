# Larger-model LLM training extension

This is a follow-up to Phase 5, not a declaration that every subsequent product
phase is complete. It uses a real larger pretrained model and actual LoRA
updates. Production inference and deterministic finance remain unchanged.

## Reproduction

Use a new private output directory. The Phase 5 industry split archive and
previously verified Phase 3 combined reviewed corpus are prerequisites.
`phase6_strategy_cases.py` defines original hypothetical exercises, with
scenario-disjoint train, validation, and test partitions.

```bash
# Python 3.12, separate environment; exact tested CPU dependencies.
python -m pip install torch==2.8.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r llm/requirements-phase5-cpu.txt
python llm/fetch_phase6_base.py /private/qwen05
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python llm/phase6_qwen_lora.py \
  /private/qwen05 /private/phase5_industry /private/phase3/combined/review_corpus \
  /private/qwen_extended --epochs 6 --patience 2 --threads 6
```

The pinned Qwen2.5-0.5B-Instruct base is Apache-2.0, revision
`7ae557604adf67be50417f59c2c2f167def9a775`. Download hashes are recorded in
`fetch_phase6_base.py`. Use the same matched tokenizer.

The CPU trainer freezes the base, injects FP32 rank-8 LoRA parameters into
q/v/o attention and down projections in the final six decoder layers, and
uses bfloat16 model computation on supported CPU. Frozen prefix input
activations are captured in an ordinary no-gradient forward; the same suffix
is executed with the captured attention/position arguments. A real-token
equivalence check is run on the first batch of each task. The initial
interrupted-hook implementation failed its check and was abandoned before
training. The corrected ordinary-forward capture passed with zero max absolute
real-token error for all three checked task types. The model has zero
attention dropout; frozen features remain fixed between epochs.

Loss only projects active target positions into vocabulary logits. Book text
uses rotating disjoint one-third target offsets each training epoch while
retaining full context, and full target tokens during validation/test. It is
a sampled causal LM objective, not exhaustive full-corpus training. Industry
and strategy instructions use assistant-only loss. Task batches stay
homogeneous; checkpoint selection averages the three validation losses equally.
The cap is six epochs, early stopping after two validation epochs without
a material improvement (0.002 loss threshold).

## Data boundaries

- 96 book windows from 48 disjoint train pages; 12 validation and 12 test
  windows on separate page blocks. Source: Dean A. Shepherd & Holger Patzelt,
  *Entrepreneurial Strategy: Starting, Managing, and Scaling New Ventures*
  (2021), Palgrave Macmillan, https://doi.org/10.1007/978-3-030-78935-0,
  CC BY 4.0 https://creativecommons.org/licenses/by/4.0/. Selected
  author-prose text was normalized, tokenized, and sampled; no endorsement
  is implied. Restricted books and unclear rights remain excluded.
- 156 real CC0 Wikidata company descriptions from frozen Phase 5 train
  partition, 51 India-linked; 39 each validation/test, 13 India-linked
  each. Mapped labels are heuristic rather than individually human-reviewed.
- 64 original strategy exercises for training; 16 validation; 24 test.
  Eight topics cover discovery, pricing, GTM, scaling, audience, market,
  risk and finance. Hypothetical scenarios and authored answers draw on
  reviewed book/official-source project notes. They are not company outcome
  observations or answers from real founders.
- Indian and international scenarios are represented, but English only.
  No user-provided business record or unlicensed original book text is sent
  externally.

The strategy test checks strict JSON with three named fields, three
field-specific concept keyword groups, and a narrow unsupported numerical
claim/guarantee pattern. This proxy is not an independent expert review or
general strategy accuracy. Held-out book perplexity measures next-token
prediction, not factuality. Industry evaluation uses strict exact generation.
Full baseline and selected adapter are evaluated on held-out prompts only
after checkpoint selection. Tests and metrics are private until results
are finalized. Larger 1.5B+ GPU QLoRA, larger licensed data, broader held-out
founder questions, grounding hallucination and financial-tool adherence
tests remain necessary for a reliable production advisor.

## Local inference

Load the pinned model and matching tokenizer; import `inject` and `restore`
from `phase6_qwen_lora.py`, use the default six layers, and restore the private
`adapter.safetensors`. This is a custom safe tensor LoRA state, not a full
model or standard drop-in PEFT package. Verify its recorded SHA-256 first;
do not load untrusted joblib or pickle files. Keep the current backend
provider and deterministic finance tools active until deployment gates pass.

## Optional GPU continuation

The separate `phase6_gpu_qlora.py` runner targets Qwen2.5-1.5B-Instruct
at revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` (Apache-2.0).
Use a user-authorized CUDA runtime such as a free Colab T4 where available.
The private notebook/data handoff is saved outside the repository. The input
ZIP contains an explicit license/source manifest, checksums, and three
group-disjoint splits of 8,064 CC0 company descriptions, 72 reviewed CC BY
book pages, and 104 original scenario exercises. Only selected author-prose
text is included. It excludes all restricted books and business-user data.
No account credentials are needed. The runner verifies the pinned base
revision, archive hash on resume, individual split checksums, and split
separation; it never publishes data or weights.

The default run samples up to 100 companies per industry; the CPU preflight
with the matching Qwen tokenizer selected 1,282 company rows, including 318
India-linked, 102 book token windows and 64 unique training scenarios. The
scenarios repeat five times per epoch, for 1,704 total presentations per
epoch rather than 1,704 unique training examples. It uses standard PEFT
rank-16 LoRA across all attention/MLP projections on an NF4 4-bit base,
six epochs maximum, cosine LR and early stopping on validation strategy loss.
Best-checkpoint selection happens before held-out generation evaluation.
Checkpoint persistence on Drive is optional and initiated by the user. The
notebook requires free GPU availability and enough session time; no paid
runtimes are started by the project. CPU preflight verified data preparation before the completed owner-run CUDA
experiment recorded below. No general business-advice accuracy claim is made. The notebook downloads a private result ZIP for
review. Use fresh held-out scenarios for later production acceptance because
these scenario exercises are now part of the reproducibility code.

To reproduce the private source bundle after authorizing this specific licensed
subset for a private GPU transfer:

```bash
python llm/phase6_export_gpu_bundle.py /private/phase5_industry \
  /private/phase3/combined/review_corpus /private/BizPilot_GPU_Training_Data_Private.zip \
  --authorized-private-gpu
```

The original review manifest was intended for private evaluation, not blanket
training or external-provider authorization. This export deliberately
limits scope to the identified CC BY edition with verified page hashes and
requires explicit authorization for the private GPU experiment. The user
chooses whether to upload the resulting archive to their own Colab runtime.
The reproduced bundle matched every record in the prepared handoff.


## Measured CPU training and held-out evaluation

Actual completed run: six epochs, 330 optimizer updates, 497,664 trainable
adapter parameters. Epoch 6 was selected by combined validation loss.
The private adapter passed all finite-value and hash checks. Validation
industry loss reached a minimum at epoch 4 and rose slightly thereafter;
the combined validation score continued improving. Extra epochs are not
automatically better for every task.

| Validation epoch | Book loss | Industry loss | Strategy loss |
|---|---:|---:|---:|
| Base | 3.559 | 0.540 | 3.858 |
| 1 | 3.460 | 0.208 | 3.127 |
| 2 | 3.365 | 0.149 | 2.825 |
| 3 | 3.287 | 0.105 | 2.681 |
| 4 | 3.237 | 0.098 | 2.599 |
| 5 | 3.218 | 0.104 | 2.543 |
| 6 | 3.186 | 0.114 | 2.497 |

| Held-out metric | Pretrained base | Selected adapter |
|---|---:|---:|
| Industry exact-match | 13/39 (33.3%) | 26/39 (66.7%) |
| India-linked industry exact-match | 4/13 (30.8%) | 10/13 (76.9%) |
| Strategy JSON schema | 1/24 | 24/24 |
| Strategy strict lexical rubric | 0/24 | 6/24 |
| Book token loss | 3.626 | 3.469 |
| Industry token loss | 0.607 | 0.265 |
| Strategy token loss | 3.868 | 2.537 |

These are limited, non-production metrics. They do not establish answer factuality,
real-world business outcomes, expert approval, or general founder-advisor accuracy.
The independent ML classifier and RAG pipeline remain unchanged; do not compare
these 39-row generation scores directly to earlier classifier scores on a
different test set. See the aggregate JSON for the exact counts and losses.


## Verify the returned GPU archive (offline)

Keep the original input ZIP unchanged. After the Colab notebook returns
`BizPilot_Qwen_1.5B_GPU_Result.zip`, copy it to a private directory, not
the repository. From the checkout run (Python 3.12, standard library only):

```bash
python llm/phase6_verify_gpu_result.py /private/BizPilot_GPU_Training_Data_Private.zip /private/BizPilot_Qwen_1.5B_GPU_Result.zip
```

The checker rejects mismatched bundle/manifest, model revision, training
configuration, checkpoint metadata, selected counts, missing or duplicated
test predictions, inconsistent generation scores, unexpected archive members
and malformed adapter byte ranges. It permits only the exact optional
`adapter/training_args.bin` (up to 64 KiB) as opaque CRC-checked data; this
potentially pickled file is never deserialized or loaded. It recounts both models' generation
metrics against the frozen test rows and checks LoRA tensor configuration,
parameter count and SHA-256. Only an aggregate report is printed: no example
text or model weights are published. Test losses are checked for finite,
nonnegative values, not independently recomputed.

This is an offline **consistency** check, not an attestation of GPU execution,
model performance or identity of the model that produced the captured outputs.
A valid receipt is not a production release gate. Evaluate fresh founder
scenarios, retrieval grounding, abstention and deterministic financial-tool
adherence before considering activation. No additional training or GPU
execution is claimed by the verifier. The existing provider is unchanged.

Run the dependency-free synthetic receipt and existing GPU data tests:

```bash
cd llm
python -m unittest -v test_phase6_verify_gpu_result test_phase6_gpu_qlora
```


## Completed owner-run GPU experiment (22 December 2026)

The owner supplied a completed private Colab T4 result archive. The offline
verifier matched the original private bundle SHA-256, split manifest, selected
test IDs, trainer checkpoint metadata, exact rescored predictions, adapter
configuration, 392 tensor headers (18,464,768 saved parameters), byte ranges
and CRC. The aggregate-only receipt is
[`llm/results/phase6_qwen_gpu_qlora.json`](../llm/results/phase6_qwen_gpu_qlora.json).
No raw training examples, row-level outputs, weights, or pickled files are
committed. This is consistency verification, not independently regenerated
model outputs or GPU attestation.

The run reports 4,715.12 seconds including evaluation (78.59 minutes);
three epochs and 321 optimizer updates completed out of a six-epoch cap.
The strategy validation objective selected checkpoint 107 (epoch 1):

| Checkpoint | Industry validation loss | Strategy validation loss | Book validation loss |
|---|---:|---:|---:|
| Quantized base | 0.208 | 3.669 | 2.879 |
| Epoch 1 | 0.050 | 2.592 | 2.452 |
| Epoch 2 | 0.048 | 3.373 | 2.358 |
| Epoch 3 | 0.076 | 3.868 | 2.479 |

Later training worsened strategy validation loss. Early stopping with patience
two preserved the first checkpoint. The selected adapter was compared to
its own disabled-adapter quantized base on the frozen test cohort:

| Held-out metric | Base | Selected adapter |
|---|---:|---:|
| Industry exact-match | 28/39 (71.79%) | 31/39 (79.49%) |
| India-linked industry exact-match | 11/13 (84.62%) | 12/13 (92.31%) |
| Strategy JSON schema | 0/24 | 24/24 |
| Strategy strict lexical rubric | 0/24 | 7/24 (29.17%) |
| Strategy field hits | 0/72 | 48/72 |
| Industry test loss | 0.340 | 0.107 |
| Strategy test loss | 3.693 | 2.733 |
| Book test loss | 2.922 | 2.610 |

**Decision:** retain the private adapter as a research artifact, not an approved
production model. The weak strict rubric, small authored cohort and heuristic
company labels do not establish founder advice accuracy. More epochs on the
same data are not justified by validation. Next: diverse tool-assisted
business cases and independent evaluation of argument extraction, grounded
claims, abstention, and deterministic financial consistency. The serving
provider and deterministic financial engine remain unchanged.

Local verification: 17 synthetic receipt tests plus 3 existing GPU data
tests passed; actual private bundle/result consistency verified. No model
weights were loaded. The test losses are reported by the runner, not
independently recomputed.
