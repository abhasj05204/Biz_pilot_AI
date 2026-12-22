# Phase 4 — reviewed knowledge, local semantic retrieval and evaluation

## Runtime and evaluation boundary

The production-intended **development** manifest now has 28 original BizPilot
notes (including 12 new source-backed explanations, 1,441 words) with 29
chunks, 2,685 total words. New notes are independently worded explanations
and practical BizPilot applications of public SBA/FTC/NIST guidance and
research by Dean A. Shepherd and Holger Patzelt. Their manifest binds source
URL, publisher, source rights URL, review date, SHA-256 and scope. This adds
source-backed guidance without copying third-party PDFs. It is not a
licensed release of those PDFs, live market research, or a general commercial
legal review. No notes are approved for model training.

The prior Phase 3 private corpus (96 readable pages, 31,403 words, 248 chunks)
is indexed and evaluated separately, entirely on CPU with local weights.
The 31 withheld PDFs remain excluded. Runtime rejects both the private
manifest purpose and item-level explicit false release/external-provider flags,
even when the latter appear in a differently named manifest. No private data
or vectors, model weights, API secrets or raw PDF excerpts are included in Git.

## Implementation and activation

- Lexical retrieval works without an embedding model. Dense uses real
  384-dimensional normalized MiniLM embeddings; hybrid combines ranks via
  reciprocal rank fusion. Exact cosine search is adequate at this scale;
  do not add a hosted database until measured growth warrants it.
- The SQLite snapshot stores vectors, count/dimension, checksums, corpus and
  exact local model fingerprints. A full snapshot is replaced transactionally;
  removed sources or changes to text, scope, metadata, model files or ordering
  invalidate the snapshot. The text and citation metadata are never stored in
  this cache; the runtime reloads and validates the manifest. Corrupt data
  fails closed and requires rebuilding the disposable cache.
- Founder Studio and the grounded analysis API retrieve from the anchor idea
  plus four planning facets and diversify source IDs; at most eight excerpts
  within a bounded text/scope budget. Source scope is passed to the provider
  and displayed in the evidence view. Empty evidence and absent or unknown
  citation IDs cannot be labeled a grounded response. The prompt explicitly
  distinguishes related guidance from confirmed facts and asks the model
  to mark missing facts as assumptions. Citation ID validity is not semantic
  faithfulness or answer accuracy.
- Lexical remains the zero-configuration default; use dense on a local CPU
  for higher top-five source coverage in this experiment. Hybrid ranked the
  first relevant source earlier, but dense recovered more relevant source
  labels. A larger independent benchmark is required before a production
  default change.

### Reproduce on a local computer (no external inference or paid vector store)

From repository root, with Python 3.12 and a private directory **outside** the checkout:

```bash
python -m pip install -r backend/requirements-dev.txt
python -m pip install torch==2.8.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r backend/requirements-embeddings.txt
python rag/fetch_embedding_model.py ../bizpilot-embedding-model
python rag/fetch_embedding_model.py ../bizpilot-embedding-model --verify-only
cd backend
python -m app.phase4_benchmark ../rag/knowledge/manifest.json ../rag/evaluation/phase4_cases.json \
  --model-path ../../bizpilot-embedding-model \
  --index-path ../../bizpilot-vectors.sqlite3 --output ../../bizpilot-retrieval-results.json
```

The model registry pins [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, model card's Apache-2.0
license and exact file hashes. Fetching only the allowlisted safe weight and
configuration files is a one-time public download; inference uses local-only
loading and disables remote code. Use separate cache files for private and
runtime corpora. Downloads and dependencies are not embedded in the repository.

Set `BIZPILOT_RAG_RETRIEVAL_MODE=dense`,
`BIZPILOT_RAG_EMBEDDING_MODEL_PATH` to the absolute acquired model directory,
and optionally `BIZPILOT_RAG_INDEX_PATH` to an absolute private cache path.
Set `BIZPILOT_RAG_MANIFEST` to the absolute runtime manifest. Start the
backend as usual; no provider key is required for local planning. The default
Docker Compose image is intentionally lightweight/lexical; local Python is
the validated dense setup. To reindex, stop API processes and delete the
disposable cache or choose a new path. Never use the private manifest as a
runtime corpus. CI reproduces only the publicly tracked notes.

## Measured results (22 December 2026)

Actual local CPU execution: Python 3.12, PyTorch 2.8.0+cpu,
sentence-transformers 5.1.2, transformers 4.57.1, two CPU execution threads.
The runtime suite has 24 answerable and 6 unanswerable prompts; the private
suite has 18 answerable and 6 unanswerable prompts. Questions and relevance
labels were authored after reading source metadata/content, frozen before
running retrieval, and are **not** independent human annotations. Page-level
labels in the private set are page document IDs, not exhaustively judged
chunk labels. Multiple labeled documents may support one question.
Hit@5 = fraction of answerable queries with at least one labeled document
among five chunks; recall@5 = average fraction of all labeled documents
recovered; MRR@5 = average reciprocal rank of first labeled hit.

| Cohort | Mode | Hit@5 | Recall@5 | MRR@5 |
|---|---|---:|---:|---:|
| 28 runtime notes | Lexical | 83.33% | 68.75% | 0.7271 |
| 28 runtime notes | Dense | 95.83% | 81.25% | 0.7618 |
| 28 runtime notes | Hybrid | 91.67% | 79.17% | 0.8347 |
| 96 private PDF pages | Lexical | 77.78% | 60.19% | 0.4546 |
| 96 private PDF pages | Dense | 77.78% | 65.74% | 0.6685 |
| 96 private PDF pages | Hybrid | 77.78% | 57.41% | 0.7130 |

All systems returned positive-scored candidates for all six unanswerable
questions in each corpus. These include requests for unavailable local facts,
rates or specific laws as well as unrelated topics. This exposes a genuine
retrieval-versus-answerability gap; no universal score threshold or
answer-accuracy percentage is claimed. Independent factuality evaluation,
more source coverage and calibrated abstention remain release work.

Runtime dense cache measured 241,664 bytes, 1.02 seconds to build and
0.0065 seconds to reopen (model load excluded). Private cache measured
2,002,944 bytes, 9.65 seconds to build and 0.043 seconds to reopen.
Both round trips reproduced the exact normalized vectors. These timings
describe this environment, not deployment SLAs.

The runtime suite and complete per-query ranking/metric receipt are
`rag/evaluation/phase4_cases.json` and `rag/evaluation/phase4_runtime_results.json`.
The privately retained evaluation archive contains the private case labels,
result receipt, exact vector snapshot and model registry (no PDF text).
ML classifiers and LLM weights were **not** trained during Phase 4.
