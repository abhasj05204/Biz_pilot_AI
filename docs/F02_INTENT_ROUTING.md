# F02 intent routing and input validation

Open Manual tools → Ask BizPilot. The new account-gated `POST /api/v1/guarded/route` endpoint accepts a question, up to five previous questions, and an optional calculation confirmation. No conversation state is stored by the API. The frontend keeps this context in memory until the question is reset.

- The router distinguishes finance, market sizing, market research, competitors, strategy, launch, growth, risk and general guidance. A question can return multiple tasks, with semicolons providing explicit boundaries between tasks.
- Financial and market sizing paths reuse the existing Pydantic contracts and deterministic calculator. Each task returns extracted inputs, missing fields and conflicts. A result requires an explicit confirmation and complete valid inputs.
- Use labeled numeric inputs such as `monthly units 200; price ₹500; unit cost ₹250; annual fixed cost ₹1,20,000; cash ₹1 lakh`. Finance uses monthly volume and fixed cost. Market sizing uses annual spend per buyer. Labeled annual finance amounts and monthly spend are converted to the calculator periods. Use one currency throughout and state it on each monetary field if using currency symbols or codes. Percentages are percentage points.
- A follow-up like `cash ₹1 lakh` fills a missing field. Use `update price ₹600` to replace a prior value. Restart the question to clear earlier assumptions. Ranges and contradictory values require clarification. Unrecognized formulations require restatement with the listed field names.
- Research and competitor requests go through the existing verified-evidence boundary. The guidance library supplies educational excerpts for suitable requests. A library error returns an unavailable state for that task. A caller that supplies the existing strategy profile can request deterministic business-model comparisons. Strategy generation and expanded factual data integration belong to later phases.

## Verification

The separate frozen evaluation fixture includes 108 single-intent and six multi-intent questions. Exact matching on the complete intent set scored **105/114 (92.1%)**. Nine indirect formulations fell back to general guidance. This is a project-authored diagnostic set, with no claim about success rates on arbitrary live queries.

Run `python backend/evaluation/evaluate_f02.py` from the project root. Backend regression tests cover each of the nine required calculator arguments with and without confirmation, two calculators, invalid and contradictory inputs, explicit updates and mixed tasks. The added browser test exercises clarification, retained inputs, confirmation and reset. GitHub Actions records suite outcomes for the PR.
