# Retrieval evaluation

Existing source-level evaluation is complemented by app.chunk_eval.evaluate_chunks. Label relevant chunks by (source_id, word offset) against a frozen corpus and chunking configuration. Keep evaluation questions separate from corpus development and tuning.

Report macro recall@k, precision@k (denominator k even when fewer results return), MRR@k, duplicate hits and per-query failures. Compare lexical and dense indexes using identical labels and k. Include business model, pricing, finance, risk, audience and launch questions. Separately evaluate unanswerable queries and citation faithfulness.

Unit tests use synthetic chunks; they do not establish real corpus quality. Reviewed expanded corpus, independent annotations, dense-index comparison and grounded answer evaluation remain pending.
