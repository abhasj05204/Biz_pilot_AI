# Dense retrieval prototype
SQLite persists normalized vectors and provenance; exact cosine search is intended for small corpora, not production-scale ANN. The optional sentence-transformer adapter loads only a locally acquired model, with remote code disabled. Model identity must include revision; changing embeddings requires reindexing. No actual model weights or reviewed corpus have been acquired. Ingestion accepts reviewed UTF-8 text with source URL and license metadata; permission flags require human verification. Replacing a source is transactional, but full corpus refresh is not atomic and removed sources need explicit deletion. Tests use fake vectors only. Live RAG generation, citation verification and retrieval evaluation remain pending.

## Runtime integration
Default lexical mode is unchanged. Install backend/requirements-embeddings.txt separately. Obtain a reviewed, revision-pinned local model directory; set BIZPILOT_RAG_RETRIEVAL_MODE=dense or hybrid and BIZPILOT_RAG_EMBEDDING_MODEL_PATH. CPU vectors are built in memory at first use; restart after changes. Hybrid uses reciprocal rank fusion with constant 60. Run python -m app.evaluate_retrieval MANIFEST CASES --mode lexical from backend, then repeat with dense/hybrid and --model-path. Cases use query and relevant_source_ids. Manifest hash alone does not fingerprint document contents. Real model benchmark pending.

## Phase 4 implemented

This initial prototype description is historical. The current implementation,
pinned local model, optional persistent SQLite snapshot, measured real
embedding retrieval results, clear data boundary and activation instructions
are documented in [Phase 4 RAG](PHASE4_RAG.md).
