# ADR 0007: Assistant generation, guards and streaming

**Status:** accepted · **Date:** 2026-11-29

- Gemini is called through `LLMClient` (google-genai SDK, automatic function calling off) so our
  code runs every tool. Tests use a scripted fake.
- **Guards run before anything is streamed.** The answer is generated in full (with up to 3 tool
  rounds), the numeric and citation guards run, and only then are tokens sent over SSE. True
  token-by-token streaming would show text that a guard might later remove, which §7 forbids.
  The cost is a little latency before the first token.
- The numeric guard allows only figures that appear in tool results, the bill context or the
  user's message. On failure it regenerates once with a correction note, then drops the
  sentence and adds "I couldn't verify that figure."
- The citation guard removes `[cN]` markers that were not retrieved this turn. It also drops
  sentences that make official/regulatory claims without a valid citation.
- The quota is enforced atomically in `ai_usage` (per user per day), plus a global daily cap.
- Retrieval is hybrid (vector + full-text, RRF k = 60). Without a Gemini key it runs keyword-only and
  says so (`mode: "keyword"`).
