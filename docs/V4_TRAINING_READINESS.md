# V4 readiness — NO TRAINING

Stage 3B improves the integrated system and creates 251 original candidates; neither a raw Qwen evaluation nor a trained V4 is available. No model was promoted. Training-approved count is zero. The prior 23,455 legacy recognized pairs are not evidence of quality or rights. Do not train with provisional candidate or private quarantine files.

Required release gates:
1. Run private owner notebook; verify source manifests, recovery counts, exact duplicates, contradictions, proposed repairs and source provenance.
2. Adjudicate semantic/lexical/public/cross-split flags by comparing actual scenarios, labels and input differences. Review missing usage rights, factual claims, sensitive data, conversation and tool correctness. Do not use threshold alone to discard valid distinct cases.
3. Expand with original non-repetitive scenarios covering category gaps; independent review and approved-volume target 20k. No numeric resampling to inflate count.
4. Real pinned Qwen2.5-1.5B-Instruct tokenizer revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306: measure full chat template input IDs, final answer span (including template suffix), prefix lengths and percentiles (512/1024/2048/4096 counts). Old report counting 2 encoding keys was invalid; new routine tests actual sequences and prefix alignment. Actual lengths pending. Don't set sequence length or batch size based on placeholder measurement.
5. Freeze accepted splits and hashes, independent review / protected holdout acceptance per approved protocol. Never tune against protected holdout.
6. Future V4 plan only after gates: choose context length from observed percentiles, avoid assistant truncation, verify packing and completion masking, compare base and adapters with same inference conditions, checkpoint/resume, evaluate numeric safety and subjective recommendations separately. Free Colab only if owner approves future training. No V4 training in this stage.

Current integrated public BIB 799/800 is tuning-exposed contract evidence and not raw model correctness. Stage 2 and Stage 3 PRs stay open, unmerged. No Stage 4 implementation.
