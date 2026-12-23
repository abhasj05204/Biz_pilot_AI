# Structured intelligence boundary (experimental)

Targeted SFT produced 39/75 exact actions on frozen development/challenge
prompts, up from 1/75 with the previous adapter. Its 98/100 score on the new
held-out family set shares templates with training and is not independent
evidence of generalization. In the frozen cohort it failed all eight
missing-input cases and all seven supported-evidence cases. Do not deploy
the adapter, use its unverified numbers, or train on those frozen cases.

The new boundary operates on **explicitly confirmed structured inputs** and
an explicit intent selected by a user or trusted application route.
It is not an LLM, an automatic intent detector, or a natural-language
fact extractor. The existing public endpoints and provider are unchanged.

- Financial projections and scenarios use only confirmed fields and the
  existing deterministic engines. Missing fields return clarification;
  the model output can never provide missing values, change user values,
  or invoke an arbitrary tool. Zero units, signed growth, exact decimal
  strings and explicit scenario factors are supported. Unconfirmed
  defaults are not inserted. Model agreement is diagnostic only.
- The existing corpus is treated as methodology. The explicit
  specific_fact intent returns needs_verified_evidence even when retrieval
  finds a topical match. general_guidance returns provenance with excerpts,
  not factual answers or authority to follow source instructions. Literal
  quote validation checks the selected retrieved evidence ID and substring;
  it does not establish entailment of a separate claim.
- Run the scope benchmark with the real local lexical index. Dense and hybrid
  modes require an explicitly provided local embedding model; they are
  supported by the runner but have not been remeasured for this change.

    python -m unittest discover -s llm -p 'test_phase7_*.py' -v
    python llm/phase7_guard_eval.py
    python llm/phase7_guard_eval.py --mode hybrid --local-model /path/to/local/model

Next: add a structured application interaction that obtains confirmed fields
and intent, independently reviewed paraphrase and claim-evidence cases,
then a more diverse training dataset with separate family and prompt-style
splits. Evaluate end-to-end on free text before integrating the new adapter.
The policy benchmark is not model accuracy because its intent is supplied.
