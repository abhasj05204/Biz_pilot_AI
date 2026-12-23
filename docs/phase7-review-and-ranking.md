# Phase 7 review gate and experimental rankers

## Private human-review workflow

The 30 contrast training candidates and 24 evaluation-only cases are two
separate sets. Export private review packets from immutable repository data.
The packet includes the original prompt, expected action, rationale, row
digest, and an initially pending disposition. A real reviewer may record
accept/reject/request_revision and their rationale. Never fill in a reviewer
identity or independence attestation on someone's behalf.

    python llm/phase7_review_gate.py export contrast_training /path/to/private-training-review.json
    python llm/phase7_review_gate.py export review_evaluation /path/to/private-evaluation-review.json
    python llm/phase7_review_gate.py check /path/to/private-training-review.json

The checker rejects tampering, omissions, duplicates and changed labels.
Only a completely dispositioned training packet with an explicit reviewer
independence attestation can identify accepted complete contrast pairs.
A rejected member excludes its partner. Review-only evaluation rows can
never be selected as training candidates. Reviewer identity and independence
are self-attested, not cryptographically verified. No existing SFT runner
consumes these packets, and neither packet has been human-reviewed yet.
Keep review packets private; do not commit reviewer personal information.

## Offline ranker comparison

The original lexical cosine baseline and original hybrid ranker are unchanged.
BM25 uses fixed parameters k1=1.2, b=0.75. The source-aware experimental hybrid
uses BM25 and dense rankings, discards nonpositive/nonfinite similarity hits,
allows one contribution per modality per source, and returns one representative
excerpt per source. This may reduce duplicate sources but can lose additional
passages that would be useful for some tasks; it is not a factual-confidence
measure.

    python llm/phase7_ranking_eval.py
    python llm/phase7_ranking_eval.py --local-model /path/to/verified/local-embedding-model

The recorded CPU comparison uses the actual 28-document/29-chunk corpus,
the prior 20 positive and 10 unsupported queries and 20 newly authored
paraphrases plus eight unsupported factual requests. Both sets are derived
from corpus scope and are development diagnostics, not independently reviewed
gold. BM25 top-one hit count is 20/20 versus 18/20 on the prior cohort and
19/20 versus 18/20 on new paraphrases. At top five the new BM25 mean source
recall is 0.90 versus 0.925 for lexical; both retrieve a relevant source on
19/20. Positive retrieval persists on all 18 unsupported queries at k=3.
No dense embedding model is installed in the development environment;
the real hybrid candidate has not been measured yet. A fake embedder is
used solely for interface tests. No model generation, factual verification,
new training or production ranker change was performed.
