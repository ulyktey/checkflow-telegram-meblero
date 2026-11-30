# Feature 6 — Evaluation

## Implementation status

Implemented a versioned strict JSON Schema prompt, configurable Responses API model, private base64 image input, output validation, payable-total semantics, unconfirmed extraction persistence with image hash/model/prompt provenance, bounded job retry, and extraction status/candidate display in the reviewer UI. When a high-confidence payable total has no currency, UAH is applied as the default and the original model output remains unchanged. The configured default model `gpt-6-luna` supports image input and Structured Outputs. The worker receives the OpenAI key; the API and UI do not.

Python source files passed AST syntax parsing. No test suite, container build, live OpenAI request, or PostgreSQL migration was run.

## Evidence still required

- Apply migration `006_receipt_extraction.sql` after migrations 001–005 and provide `OPENAI_API_KEY` to the worker.
- Verify a valid receipt persists an unconfirmed candidate with matching image SHA-256 and correct model/prompt provenance.
- Verify subtotal, tax, tendered amount, change, uncertain amount, invalid date/currency, and unreadable image outcomes.
- Simulate timeout, rate limit, refusal, incomplete output, invalid schema, and provider authentication failure; confirm bounded retries and retained source media.
- Verify the UI shows progress, failures, missing totals, and uncertainty without implying confirmation.

Feature 6 is implemented but not marked complete until the evidence above is recorded.
