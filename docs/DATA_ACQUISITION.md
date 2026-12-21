# Commercial-first data acquisition

See [the phase 2 snapshot](../data/PHASE2.md) for acquired sources. Registry status records acquisition separately from release approval. Review exact version, upstream rights, attribution, privacy, geographic relevance, allowed AI processing and redistribution before ingestion. Keep raw data outside the public repository. Record checksums, retrieval dates and transformations. Do not send restricted content to external providers.

## Priority
1. Wikidata: expand industry taxonomy and independent startup labels. Existing company classifier scored 80.17% accuracy but only 64.29% on 28 assistant-authored startup cases (run 50631086266, macro F1 0.6212454212454211). Do not deploy as authoritative classifier.
2. World Bank WDI and India OGD: use dated, geography-specific observations as evidence, not generic training labels.
3. UCI retail, bank and shoppers: isolated benchmarks only; no extrapolation to arbitrary startups.
4. Build original business instruction examples with deterministic finance answers, reviewed by humans; split by scenario family before tuning.
5. FinQA, SEC and enterprise microdata remain on hold pending upstream rights and terms. Current OpenStax entrepreneurship edition requires written permission for AI ingestion.

## LLM candidate
Qwen2.5-1.5B-Instruct (https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) lists Apache-2.0 and 1.54B parameters. Candidate for a bounded LoRA experiment on free cloud GPU, not a replacement for the current Groq model. Compare base vs adapter on held-out structured output, grounding, arithmetic and business quality. Continued pretraining is optional and must justify its cost and data rights. No GPU availability assumed.

## Startup-domain result
https://github.com/abhasj05204/Biz_pilot_AI/actions/runs/50631086266
18/28 correct, macro F1 0.6212454212454211. Small authored suite, not independent. Company-domain gate passed but transfer is insufficient for release.
