# Stage 4 experimental V4

The project owner authorized experimental adaptation on eligible Stage 3F provisional examples. The aggregate owner report and manifest record 661 provisional rows across 523 training, 77 validation, and 61 test candidates. Production-approved rows remain zero. Stage 3F calibration passed 16 of 32 expanded judge probes. Stage 4 uses the existing deterministic reference and production tool schemas.

1. Open the Stage 4 notebook in free Colab, select T4, and run all with the same Drive account used for Stage 3F.
2. The notebook checks owner receipts and source files, preserves splits, checks cross-split prompt embeddings, screens likely unsupported claims and personal data, and freezes eligible rows. The filters are conservative heuristics for prose. They are not equivalent to fact verification or independent review.
3. Training starts from the pinned Qwen 2.5 1.5B base after native NF4 quantization and a real adapter forward/backward. The notebook uses FP16, microbatch one, accumulation 16, rank 16, cosine AdamW, and up to three epochs. Selection uses validation loss with early stopping.
4. Model and optimizer state, scheduler, scaler and random state are persisted every five updates and at epoch boundaries. Restart the same notebook and keep the printed run ID. Run one Colab session per run directory. Run identity includes the software versions, hardware identity, source receipt, code and frozen data.
5. The adapter comparison runs with common FP16 precision, greedy generation and the frozen eligible test split. Structured labels are scored deterministically. Subjective examples and potential claim failures are available for rubric review on Drive. Missing or mismatched adapters are reported. Historical results and the integrated-system score are not substitutes for current paired scores.
6. Return only the aggregate results ZIP. Model weights, frozen data and predictions stay on Drive.

Owner-side GPU execution, real resume through interruption, measured model quality, and independent production acceptance remain pending. The protected benchmark remains closed. PRs #101 and #102 stay unmerged.
