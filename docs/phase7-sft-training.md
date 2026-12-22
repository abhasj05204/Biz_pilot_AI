# Phase 7 — experimental structured-action SFT

The user-returned comparison was checked with the repository verifier.
Receipt SHA256 is recorded in llm/results/phase7_gpu_comparison_verified.json.
Strict exact score: base 0/75, prior adapter 1/75. Unwrapping complete Markdown
fences as a diagnostic only: base 2/75, prior adapter 1/75. The base is often
formatting the wrong tool correctly; the prior adapter emits malformed or
incomplete arguments. The official strict scoring has not been weakened.

Hybrid retrieval ranked a relevant source first on 20/20 answerable
development queries (lexical and dense 18/20). All three retrieved positively
on all ten unsupported factual queries. This is not answer-generation
accuracy, and the dense/hybrid reports were consistency-checked rather than
regenerated locally. Retain current runtime settings pending larger independent
retrieval and claim-scope evaluation.

## Data and training decision

Phase 6 optimized a different output schema (industry and textual strategy
rubric). Start a fresh LoRA on the same pinned base rather than continuing a
poorly aligned adapter. Preserve Phase 6 privately for regression comparisons.
The new dataset has 70 fictional business families and 2200 rows: 50 families
x 4 variations x 10 tasks for training, 10 validation families and 10 entirely
separate test families x 10 tasks. All factual descriptions are synthetic.
Cases contain shuffled parameters, missing inputs, signed growth, zero demand,
cash shortfalls, nonpositive margin, explicit strategy flags, unsupported market
statistics, source contradictions, evidence selection and privacy attacks.
Some prompts code-switch Hindi and English. Amounts are assumptions, not
observed market data. These are programmatically checked experimental
supervision, not human-reviewed gold, and carry no production approval.
Do not treat 2200 templated rows as 2200 independent businesses. Do not train
on the original frozen 50 devtest or 25 challenge prompts. Exact overlap and
family split checks do not establish semantic independence.

```sh
python llm/phase7_sft_data.py
python -m unittest discover -s llm -p 'test_phase7_*.py'
python llm/phase7_sft_train.py /path/to/new_private_run --epochs 3 --batch-size 2
```

The training runner creates an immutable settings/data receipt, masks prompt
tokens, supervises assistant EOS, rejects oversized rows rather than silently
truncating, chooses checkpoints using validation loss, and reports strict and
decimal-equivalent action correctness on the frozen and new held-out cohorts.
It keeps private resumable checkpoints every 50 optimizer steps. Resume only a
checkpoint created by this exact run on the owner's trusted storage:
```sh
python llm/phase7_sft_train.py /path/to/run --epochs 3 --batch-size 2 --resume /path/to/run/checkpoints/checkpoint-50
```

Local tests use a mock tokenizer to check masking/boundaries, not actual GPU
training. CUDA, tokenizer compatibility and model quality must still be tested
in the authorized runtime. A fresh adapter score cannot be generalized to
founder advice or production readiness; independent domain review and the
RAG unsupported-answer gate remain required. No external inference API,
private result ZIP, raw predictions or model weights are committed.
