# Phase 7 round 2: controlled warm-start experiment

Round one produced 11/54 semantic-exact matches on the 24 review-only plus
30 contrast diagnostic cases. Round two targets financial completeness,
evidence binding, and retrieval intent without losing old task coverage.

## Admission

The original independent CSV review pack contains two training cohorts (30 and
100 rows) and a separately held review-only cohort (24 rows). An actual
independent reviewer must complete the two training cohort CSVs, with notes.
Import them using the existing review CSV CLI; do not use the attestation flag
unless the actual reviewer is independent. The plan requires both complete
packets, checks immutable row and dataset hashes, rejects evaluation packets
as training input, excludes all members of a partly rejected group,
and requires coverage of all seven missing fields, all four claim/source
ID combinations, and all six targeted task types.

```sh
python llm/phase7_review_csv.py import contrast_training /private/contrast_training.csv /private/contrast.json --reviewer 'Actual reviewer' --independence-attested
python llm/phase7_review_csv.py import remediation_training /private/remediation_training.csv /private/remediation.json --reviewer 'Actual reviewer' --independence-attested
python llm/phase7_round2_plan.py /private/contrast.json /private/remediation.json /private/round2_plan.json
```

The reviewer identity and independence are self-attested, not remotely verified.
Unreviewed or incomplete training candidates cannot reach the independent-review GPU entry point. The explicitly experimental automated entry point below is separate.
The plan includes 400 deterministic replay rows (10 original training families,
40 examples per task; these are previously used synthetic rows, not independently
reviewed new labels) plus up to 130 independently attested candidates.
Exact prompt, group and ID overlap against all validation and evaluation cohorts
is checked; semantic similarity is not ruled out.

## GPU recipe (owner's private GPU only)

The runner verifies the exact previously received Phase 7 SFT archive and
extracts only adapter config and safetensors. It warm-starts that adapter on the
pinned Qwen2.5-1.5B-Instruct base, 4-bit NF4, with 2 epochs, batch 2,
gradient accumulation 8, learning rate 5e-5 and existing rank 16.
It uses assistant-only loss and the previous 100 validation rows to select
the minimum validation-loss checkpoint. T4 uses FP16 (not emulated BF16).
It evaluates the existing adapter and round-two adapter on the same GPU and
decoding settings; no unrelated base comparison is used to imply improvement.

```sh
python llm/phase7_round2_train.py /private/BizPilot_Phase7_SFT_Result.zip /private/contrast.json /private/remediation.json /private/new_round2_folder
python llm/phase7_round2_verify.py /private/new_round2_folder/BizPilot_Phase7_Round2_Result.zip /private/contrast.json /private/remediation.json /private/round2_verified.json
```

Outputs include only adapter safetensors, configuration, private recorded
predictions and receipt/metrics. The audit recomputes scores, checks checkpoint
selection and confirms returned weight hash differs from the original.
No changes to serving. No automatic GPU start, no checkpoint resume in this
first round-two runner (avoid loading arbitrary serialized optimizer state).
Keep outputs private; share only the result ZIP and actual completed reviews
with the project owner/authorized analyst. The verifier is consistency checking,
not an attestation of real GPU execution or independent inference.

## Evaluation

219 evaluation rows: 50 original devtest, 25 original challenge, 100 prior
same-template test, 24 review-only and 20 fixed new developer-authored
round-two development cases. The 30 contrast candidates are never treated as
a holdout, whether accepted or rejected. No evaluation rows feed training or
checkpoint selection. The new 20 cases include all seven missing financial
fields, explicit zero, fractional prices, percentage changes, scenario factors,
all four evidence ID/claim combinations, abstention and retrieval intents.
New cases are visible in source, not blind independent gold; obtain independent
review and external holdout before any model promotion. Compare each cohort
separately against the warm-start adapter and record regressions.
No actual round-two training or deployment has occurred.

The 20 new evaluation candidates also have a separate review export:
```sh
python llm/phase7_review_csv.py export round2_evaluation /private/round2_evaluation.csv
```
Review it separately; the gate always excludes this cohort from training.
Review notes are not inputs to model inference.

## Explicit automated experiment (no human-review claim)

When an independent reviewer is unavailable, `phase7_round2_automated.py`
admits only the 100 structured remediation candidates after a deterministic
prompt/label consistency audit. The 30 contrast candidates stay withheld.
The receipt records zero reviewed rows, the audit method and counts, and
`independently_reviewed: false`. It retains 400 replay rows and the same
100 validation and 219 development evaluation rows. The original human
gate remains fail-closed. Neither mode is eligible for production promotion.

```sh
python llm/phase7_round2_automated.py plan /private/automated_plan.json
python llm/phase7_round2_automated.py train /private/BizPilot_Phase7_SFT_Result.zip /private/new_run
python llm/phase7_round2_automated.py verify /private/new_run/BizPilot_Phase7_Round2_Result.zip /private/automated_verified.json
```

## Central private Drive storage

1. Create `BizPilot_AI_Central` in the owner account's My Drive. Grant Editor
   access only to named authorized accounts; general access must remain
   Restricted. Other accounts add an identically named shortcut in My Drive.
2. In Colab mount the signed-in authorized Drive, then run
   `python llm/phase7_central_storage.py initialize` **once**, in the owner
   runtime. Save the printed non-secret marker value privately.
3. In each runtime run `python llm/phase7_central_storage.py check --expected-marker MARKER_FROM_OWNER`.
   Do not initialize again in the other account. Compare marker values;
   check actual cross-account access before long training.
4. Copy (do not delete the original) the previous verified
   `BizPilot_Phase7_SFT_Result.zip` into `models/`. The runner independently
   validates its hash. Choose a unique new output directory under
   `checkpoints/` for every run; the directory contains epoch checkpoints,
   adapter, private metrics, receipt and result ZIP. Store verification reports
   under `evaluation_results/` and logs under `training_logs/`.
5. Keep private input datasets under `datasets/`. Never upload private
   weights, credentials, predictions or datasets to GitHub.

A shared My Drive folder is not an organizational Shared Drive or pooled
storage quota. The uploading account may own its files. Mount authorization
is still required for new runtimes; no credential shortcut is implemented.
This preflight does not create a missing root, and detects wrong markers and
write errors. Actual Colab shortcut behavior must be verified from both accounts.
Epoch files persist in Drive when successfully written, but automatic training
resume is not implemented; do not treat partial checkpoints as complete results.
