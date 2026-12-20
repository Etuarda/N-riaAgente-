# Validação v0.7 — 20/12/2026

## Evidências executadas
- 48 testes Python passaram (42 regressões + 6 novos R36–R41). Os 32 cenários sintéticos de branding executaram verificações de contrato (IDs, escopo, ausência de nota automática, abstenção, bloqueio de injeção); isso não verifica automaticamente cada requisito semântico do conjunto.
- Ruff check/format, ESLint, TypeScript, Prettier e build Vite aprovados. E2E Chromium: referência 5.000, CSV, SDR, CRM, chat comercial, links manuais interceptados, onboarding de marca, abstenção sem conteúdo, evidência colada, relatório e fonte, nota suprimida, revisão, handoff e persistência após reload, desktop/mobile sem overflow. Nenhum destino real enviado ou contatado.
- Construção de índice local E5 de branding: 32 vetores x 384, hash próprio. Regressão do corpus comercial: 60 vetores e hash existente preservados. PostgreSQL 16.2 + pgvector 0.6.2 real em banco temporário: indexação distinta de 60 e 32 vetores; top-5 PG/local idêntico para consulta smoke em cada coleção; CRUD, isolamento workspace, aprovação e remoção de derivados do projeto branding verificados.
- Benchmark em `docs/branding_retrieval_v07.json`: question-only baselines e variante contextual incorporando evidência sintética e expansão transparente de intenção. Rótulos originais. Não medir comportamento de LLM nem conversão.

| Coleção / estratégia | Hit@5 | Recall@5 médio | MRR@5 | nDCG@5 |
|---|---:|---:|---:|---:|
| Branding lexical | 20/32 (62,50%) | 59,38% | 0,5062 | 0,5228 |
| Branding E5 | 21/32 (65,62%) | 62,50% | 0,4740 | 0,5039 |
| Branding híbrido | 22/32 (68,75%) | 67,19% | 0,4984 | 0,5420 |
| Branding contextual | 24/32 (75,00%) | 71,88% | 0,5531 | 0,5857 |
| Sales híbrido | 44/50 (88,00%) | 53,00% | 0,6657 | 0,5009 |

O resultado contextual foi escolhido para o MVP após comparação no conjunto existente, portanto não representa holdout independente. Oito casos não recuperam card esperado no top 5. Avaliação qualitativa integral e calibração humana pendentes.

## Limites e revisão
A geração branding é controlada por regras + RAG, não há modelo visual, OCR/PDF, navegação ou ingestão de livro integral. O conteúdo pode ser incompleto para perguntas abertas; fontes conceituais não provam fatos sobre a marca. Avaliação humana confirma as âncoras e escopo, não valida empiricamente a rubrica. Segurança: autenticação e filtros por workspace, evidência selecionada, validação IDs, exclusão de derivados; sem criptografia do DB pela aplicação e sem teste de carga. Não testamos o ambiente instalado da usuária, WhatsApp real ou novo smoke de qualidade generativa do Ollama; limitação v0.6 permanece. Docker Compose ajustado para volume de índice e verificado estáticamente, não stack Docker executada. CI remoto e revisão independente serão consultados no PR.
