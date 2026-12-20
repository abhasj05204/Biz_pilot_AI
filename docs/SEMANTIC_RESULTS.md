# Semantic retrieval experiment

Actual CPU experiment: [GitHub Actions run 50629783560](https://github.com/abhasj05204/Biz_pilot_AI/actions/runs/50629783560). All three modes used the same 15 topic queries and corpus. Candidate: sentence-transformers/all-MiniLM-L6-v2.

| Mode | Recall@1 | Recall@3 | Recall@5 | MRR@5 |
|---|---:|---:|---:|---:|
| Lexical | 0.2667 | 0.4000 | 0.4667 | 0.3389 |
| Dense | 0.6000 | 0.8000 | 0.9333 | 0.7267 |
| Hybrid | 0.3333 | 0.7333 | 0.8667 | 0.5111 |

Dense recovered 14 of 15 labeled sources within five results versus seven for lexical. This is a 46.67 percentage point improvement, not a measured improvement in generated business advice accuracy. Dense is the leading candidate for a separate held-out evaluation. Do not switch the runtime default until model rights, resource use, independent labels and answer grounding are reviewed. Exact model revision and dependencies are in the run artifact. No trained custom classifier or production readiness is implied.
