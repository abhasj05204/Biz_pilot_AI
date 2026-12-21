# GPU baseline experiment

Candidate: Qwen/Qwen2.5-1.5B-Instruct. Use a CUDA runtime, existing PyTorch, and install llm/requirements-baseline.txt. Resolve model revision using huggingface_hub.HfApi().model_info(model_id).sha and record it. Generate dataset using llm/generate_finance_dataset.py, then run llm/run_baseline.py with validation.jsonl, new output path, --revision SHA and --limit 60. Save result externally. No secrets required for public weights.

Greedy decoding, strict schema and exact arithmetic scoring, per-family results. Development validation only; test split remains untouched. This is not a broad business reasoning benchmark. Record resolved package versions and GPU. Do not claim training or performance before actual execution. No runtime provider change.
