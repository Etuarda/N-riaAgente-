# ADR-005: Bounded model-driven tools and experimental query decomposition
Date: 2026-12-19. Status: accepted for private pilot, not production certification.

## Context
The v0.2 LangGraph graph gathered evidence/retrieval/catalog in a predetermined order, then asked the local LLM to select IDs. The academic rubric requires a visible model → tool → result → model decision and controlled stop. The user chose Ollama and local-only retrieval; privacy and low hardware cost remain constraints.

## Decision
Retain the deterministic graph for robust fallback, add an action loop in its final node. Use JSON-schema action envelopes rather than assuming a small model supports reliable native tool-call formatting. Local Ollama selects among read-only tools still available. Registry binds to an already authenticated record and has explicit typed arguments; no raw CSV rows, record IDs selected by model, external calls, writes, quotes, or contact. Return projected tool results to the model and verify IDs against actual returned evidence and service catalog.

A maximum of five model decisions, one concurrent inference, bounded request and logical wall-clock budget, no repeat tools, explicit early stop and strict schema. Failure yields visibly labeled deterministic fallback or blocked result for refusal/injection. The provider constrains the action enum to remaining tools, then uses a flat final schema: earlier live probes showed repeat tool calls and invalid nested final output, both recorded in docs. This is a structured action protocol implemented by the application, not a claim of native Ollama function-call support.

A deterministic Query Analyzer identifies intent and at most three explicit clauses; the experimental option fuses original/subquery rankings and reranks using query-term coverage over title/principle. Preserve baseline as default until independent holdout evaluation. Avoid unnecessary ANN indexes at 60 cards.
- Baseline: 44/50 Hit@5 (88%), mean Recall@5 53%, MRR@5 0.6657, nDCG@5 0.5009.
- Experimental: 44/50 (88%), mean Recall@5 55%, MRR@5 0.6657, nDCG@5 0.5106. The same 50 goldens were used, so this is not independent validation.

## Tradeoffs
Multiple local model requests are slower than single selection and 1.5B parameter model can still choose inadequate services. Use response contracts and human review; separate schema success from relevance or sales conversion. Use no external web provider unless explicitly approved later. Semantic indexing of arbitrary private CSV remains out of scope, with scoped textual queries retained.

## Verification
16 scripted provider behavioral tests (including actual tool registry, transport schema, refusal, injection, tool errors) and the live synthetic Ollama script. Tool log records tool name, safe enum arguments, duration, result count, step/status and token counts; never raw record or prompt. API usage cost zero; hardware/energy cost not measured. See evidence files and runbook.
