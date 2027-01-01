# V4 readiness — NO TRAINING

Stage 3B improves the integrated system and creates 251 original candidates; neither a raw Qwen evaluation nor a trained V4 is available. No model was promoted. Training-approved count is zero. The prior 23,455 legacy recognized pairs are not evidence of quality or rights. Do not train with provisional candidate or private quarantine files.

Required release gates:
1. Owner notebook and aggregate reconciliation completed: 22,825 normalized, 15,259 identical duplicates consolidated, 3,141 quarantined, 4,425 review-required, 8,215 malformed. No corrected labels/repair proposals; individual provenance and label adjudication remain pending.
2. Adjudicate semantic/lexical/public/cross-split flags by comparing actual scenarios, labels and input differences. Review missing usage rights, factual claims, sensitive data, conversation and tool correctness. Do not use threshold alone to discard valid distinct cases.
3. Expand with original non-repetitive scenarios covering category gaps; independent review and approved-volume target 20k. No numeric resampling to inflate count.
4. Real pinned Qwen2.5-1.5B-Instruct tokenizer revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306: measure full chat template input IDs, final answer span (including template suffix), prefix lengths and percentiles (512/1024/2048/4096 counts). Old report counting 2 encoding keys was invalid; new routine tests actual sequences and prefix alignment. Actual candidate lengths measured: min 94, median 120, p95 252, max 316, 37,499 total input IDs for 251 candidates. Legacy/final approved corpus lengths remain unmeasured. Don't set final sequence length or batch size from candidate-only measurement.
5. Freeze accepted splits and hashes, independent review / protected holdout acceptance per approved protocol. Never tune against protected holdout.
6. Future V4 plan only after gates: choose context length from observed percentiles, avoid assistant truncation, verify packing and completion masking, compare base and adapters with same inference conditions, checkpoint/resume, evaluate numeric safety and subjective recommendations separately. Free Colab only if owner approves future training. No V4 training in this stage.

Current integrated public BIB 799/800 is tuning-exposed contract evidence and not raw model correctness. Stage 2 and Stage 3 PRs stay open, unmerged. No Stage 4 implementation.

Owner receipt and full scope limitations: [Stage 3B](STAGE3B_DATASET_REFINEMENT.md#owner-stage-3b-receipt--dec-31). Latest implementation CI 6/6; training-approved 0.


## Stage 3C update
Stage 3C implementation: 536 technical originals and pending owner/private adjudication; 0 training-approved. Future QLoRA plan remains conditional: compare base/V1/V2/V3 under identical frozen eval, choose context/packing and batch after approved-token distribution and GPU preflight; final-turn completion loss masking, no truncation of assistant without review, checkpoint adapter+optimizer+scheduler+RNG with resume, validation-based early stopping and model selection. No fixed LR/epoch/runtime claim before data/hardware measurements. Stage 4 and V4 remain blocked.

Stage 3C owner screening and candidate-only actual token measurement completed. All 7,566 retained legacy rows untyped for numeric verification; no approved legacy rows. 536 provisional candidates (76,535 tokens, max 355, no >512, 21,407 final assistant loss tokens), 22 semantic peer flags not adjudicated. Full review packet 8,102 rows, zero reviewed/approved. Do not use these provisional data or infer final training length. No release gate relaxed.

Stage3D conditional plan from `llm/stage3d/plan.py`: pinned base, T4 FP16 NF4 double quantization contingent on native kernel forward/backward preflight, rank16/alpha32/dropout .05 attention projections, LR sweep 5e-5/1e-4/2e-4, start microbatch1 accumulation16, up to 3 epochs compared with validation-based early stopping, no packing initially, completion-only masks, checkpoint adapter/optimizer/scheduler/scaler/RNG/trainer state and dataset/config hashes. These are experimental starting values, not selected final config. Final sequence length and schedule require approved data and measured step time/VRAM; no training or runtime estimate asserted. 629 original candidates, zero approved. Actual private Stage3D owner run and independent sign-off remain open.

### Stage 3F checkpoint
Stage3E completed 7,566 dispositions and 4,032 valid AI reviews; 47 new AI review-only examples, 629 original provisional rows and zero approved. Stage3F implements targeted remediation and actual owner tokenizer checks. Conditional rank/LR/batch/epoch schedule remains in llm/stage3d/plan.py. Colab records observed hardware and optional native NF4 quant/dequant, not actual backward-pass readiness. No approved dataset, independent acceptance or Stage2 release, no V4 model execution.

## Stage 4 experimental authorization

The owner authorized experimental training on the eligible Stage 3F provisional subset. See [Stage 4 execution and acceptance status](STAGE4_EXPERIMENTAL_V4.md). Owner-side T4 results and independent production acceptance remain pending.
