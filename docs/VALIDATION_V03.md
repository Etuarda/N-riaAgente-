# Validation report — v0.3.0
All results must be read according to test type. Original data and goldens remain unchanged.

## Evidence
- docs/test_results_v03.txt: 28 tests passed: API, data ingestion, workspace isolation, secure provider defaults and 16 scripted behavioral evaluations, plus retrieval strategy endpoint. Unit mocks are not real model calls.
- docs/retrieval_evaluation_v03.json: actual multilanguage E5 ONNX run on the 50 existing goldens; baseline, vector-only, hybrid and decomposition/rerank; Hit@5, Recall@5, MRR, nDCG. Not an independent holdout or generation quality experiment.
- docs/ollama_agent_v03_initial.json: actual first live probe failed because model repeated tools. docs/ollama_agent_v03_second.json: all three tools called, nested final response invalid. docs/ollama_agent_v03.json: after dynamic enum and flat final schema, two real local full loops validated, one opt-out blocked before inference. Synthetic records only; decision appropriateness requires human review. The four earlier v0.2 smoke tests are separate.
- docs/build_results_v03.txt: TypeScript and Vite build; ESLint, Ruff and format gates run locally.
- docs/e2e_results_v03.txt: browser check passed including experimental knowledge strategy, mobile viewport and CSV workflows; historical first failure recorded in docs/e2e_initial_v03.txt. Import/navigation race fixed by atomically selecting newly imported dataset and suppressing stale responses. 
- docs/postgres_integration.json: v0.2 tested on real PostgreSQL 16.2 + pgvector 0.6.2. Actual v0.3 repeat passed, including the experimental retrieval endpoint and top-5 local/PG agreement; see docs/postgres_integration_v03.json.
- Docker Compose currently prepared, not executed here. No public deployment, remote PR, protected branch, or human review asserted.

## Scope and remaining gates
Business validation: user identified capture/conversion as pain; measured time/cost and verified conversions absent. Run private pilot, gather real observations/outcomes, and evaluate decision suitability before proposing predictive ML. No synthetic conversions.
Architecture: refactor UI feature modules and HTTP request contracts; storage adapter still shared, not full clean architecture or full RBAC. Use incremental refactoring and security review. Browser session tokens need stronger auth for SaaS.
Tests: model and ranker test sets are small, no independent held-out corpus, no automated coverage target claimed. Add load, recovery, rate limit, security testing and actual CI remote reviews. Full public portfolio demo should use only a permitted/sanitized dataset.

Production JS dependency audit (npm audit --omit=dev) returned 0 known vulnerabilities in its response. This does not constitute a complete dependency or security audit. See docs/npm_audit_v03.json.
