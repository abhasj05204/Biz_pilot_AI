# Original financial reasoning instruction dataset

Generate with python llm/generate_finance_dataset.py <new-output-directory>. Initial target 2000 training, 250 validation and 250 test examples. Three tasks: unit economics, break-even and monthly cash flow. Exact integer INR answers, including negative cash and nonpositive margins. Fixed seeds and checksums. No scraped books or user records.

Splits use disjoint unit ranges but share templates; this is a synthetic arithmetic benchmark, not independent startup evaluation. Review generated samples before training. A separate human-reviewed scenario-family holdout is required. The deterministic finance engine remains authoritative; an LLM must not replace it. Candidate Qwen2.5-1.5B-Instruct adapter training is contingent on baseline evaluation and GPU availability. No model weights trained by this workflow.
