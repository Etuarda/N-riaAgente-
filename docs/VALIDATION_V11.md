# Validação v0.11 — split deployment

## Evidências locais (27/12/2026)
- 86/86 testes API/unitários (80 regressões + 6 testes de contratos split).
- Ruff check/format, ESLint, TypeScript e build React; inventário 129/129 mantém
  os hashes de v0.10. Benchmark sintético especialistas 18/18 não é holdout.
- Dois processos Uvicorn em portas distintas, SQLite descartável na API, RAG
  sem E5 nesta execução: CORS PUT/DELETE, origem recusada, token, 3 coleções
  com ranking remoto lexical e fusão, chat sem LLM com fontes, CRUD branding.
- Parada real do processo RAG: readiness funcional em fallback, três coleções
  com modo explícito rag_unavailable e chat com rascunho/fontes.
- Chromium local indisponível (binário do ambiente ausente e download 403).
  O teste browser cross-origin foi implementado para execução no pipeline; não
  declarar aprovação local. Docker e PostgreSQL não estão instalados no host.
- O CI split-delivery exige build das imagens separadas, PG16/pgvector 129
  vetores, isolamento dos bancos/imagem/rede, HTTP, E2E Chromium cross-origin,
  falha e recuperação do RAG, geração do CSP Netlify. Conferir a execução
  remota antes de afirmar aprovações desses critérios.

## Não realizados
Provisionamento de serviços Netlify/Render/Neon, medição de RSS/latência nos
planos reais, deploy persistente, benchmark independente de recuperação híbrida
por temas, testes com conversas reais, conformidade/RBAC, LLM real ou envio
automático de mensagens. A recuperação por temas não é equivalente ao ranking
E5 da pergunta integral; nenhuma nova nota de qualidade generativa é alegada.
