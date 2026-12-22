# Phase 7: intelligence quality — development batch 1

The verified Phase 6 Qwen 1.5B adapter is an experimental baseline. Keep it immutable.
Do not repeat more epochs over the same examples simply to lower training loss.

## Candidate data

Thirty original fictional business families, ten tasks per family. The generator
reserves 20 families (200 examples) for candidate training, five (50) for validation
and five (50) for development testing. No family crosses splits. Templates are
shared, so this is not an independent benchmark. All example approvals are false;
review each label, especially ambiguous retrieval topics, before training.
The examples do not contain runtime RAG document text, real customer records,
or observed founder outcomes. Financial values are illustrative INR assumptions.

Tasks cover projections, scenarios, clarification, model-ranking inputs, retrieval
routing, unsupported statistics, evidence selection, conflicting evidence, finance
interpretation and prompt injection. Existing finance and strategy APIs remain
unchanged. Action envelopes are experimental policy labels, not an API dispatch
implementation: only the three existing computation routes mirror backend inputs.
The other labels describe model behavior; never execute actions based on these
labels without a dedicated allowlisted dispatcher and validated input.

The scorer requires explicit example IDs and reports parse, envelope, argument
contract, route and exact-label rates separately for each task. Gold-label
self-scoring tests validate instrumentation only, not model performance.

## RAG diagnostic

The runtime corpus's permissions and source scopes remain unchanged. We ran a
local lexical source-level retrieval benchmark on 28 documents (29 chunks). All
20 methodology queries returned a labeled source among the first five chunks,
while all ten unsupported fact queries also returned positively scored chunks.
The average source precision was 0.265 and source-deduplicated MRR was 0.95.
The diagnostic deliberately includes topical but unanswerable questions. Relevant
general guidance is not proof of a local statistic. A similarity threshold alone
does not establish answerability; use scope-aware claim verification or abstention.

The corpus-aware questions are a development suite, not blind evaluation; the
diagnostic did not generate answers, measure hallucinations, test dense or hybrid
retrieval, or change runtime retrieval. No retrieved passages are exported.
See aggregate JSON reports in llm/results.

## Reproduce locally

From the repository root, with Python 3.12 and Pydantic 2:

```sh
python -m unittest discover -s llm -p 'test_phase7_*.py' -v
python llm/phase7_intelligence_cases.py /tmp/bizpilot-candidates
python llm/phase7_rag_eval.py
```

The export must target a new directory. Manifest hashes identify the exact
candidate JSONL splits. The Pydantic integration tests cross-check all 30
projection and strategy profiles and 90 derived demand scenarios.
CI installs Pydantic and requires the backend modules to import.

## Next gates

1. Review and correct the first batch; add varied natural-language tasks and
   unfamiliar scenario families. Preserve the non-training splits and acquire a
   separately authored, expert-reviewed holdout. Verify permissions per source.
2. Expand diverse supervised examples in reviewed batches; track unique scenarios,
   coverage, duplication and source/license metadata rather than raw row counts.
3. Compare lexical, dense and hybrid retrieval using answerable and unsupported
   questions, including jurisdiction and time scope. Add claim-to-evidence and
   citation verification, contradiction handling and explicit abstention.
4. Build a reproducible private GPU bundle using only approved training rows.
   Compare the unadapted 1.5B baseline, prior adapter, and new adapter under the
   same prompts, decoding and evaluation. Avoid overwriting the previous adapter.
   Select checkpoints using validation only; evaluate regression and unseen cases.
5. Independently review founder-facing strategy usefulness, factual grounding,
   tool argument correctness and numeric consistency. No release approval
   based on loss, dataset size or template exact match alone.

No new GPU training, serving migration, or external-provider calls are part of
this batch. The existing production serving path stays unchanged.
