# Business plan and PDF export

POST /api/v1/plans accepts title, ISO-style currency code, original analysis request, grounded response, strategy inputs and financial inputs. It composes the plan without another LLM request. POST /api/v1/plans/pdf accepts the same payload and returns a downloadable PDF.

Use the actual grounded endpoint response and the same original request. Financial calculations and strategy scores are recomputed on the server. Client-supplied AI analysis is not authenticated; citation IDs are checked for consistency, not factual truth.

The report contains executive summary, assumptions, audience, strategy comparison, pricing, risks, launch plan, 12-month cash projection, validation questions, evidence references and limitations.

Local-only, English-language PDF baseline using standard fonts. Non-Latin scripts, visual PDF regression, frontend download integration, persistent plan storage, authentication and independent evidence verification remain pending. No raw retrieved excerpts are reproduced in the PDF.
