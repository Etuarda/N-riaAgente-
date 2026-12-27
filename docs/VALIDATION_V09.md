# v0.9 — execução incremental e critérios ainda abertos

Data: 27/12/2026. Base: snapshot PR #5 (remote 41e6cdf4...). Não é certificação de produção.
Escopo: preservação do CRM, dados, corpus, branding e modo local; referências conceituais autorais.
Não foram copiados roteiros, dados, ofertas ou casos identificáveis do material privado fornecido.

| Requisito | Implementação / limite |
|---|---|
| R48 | Gate por hash/IDs e lab/pilot; 0/60 sales, 0/32 branding aprovados. Revisão humana pendente. |
| R49–R52 | Plano tipado + SQL parametrizado e CRM/RAG; filtros registrados explicitamente; sem SQL livre. Evidência e fontes do diagnóstico, não validação semântica universal. Roteador oferece quatro rotas; consultas arbitrárias e composição complexa multirrota ainda limitadas. |
| R53 | Bloqueio por origem e CNPJ válido dentro do workspace, recusa no diagnóstico, preservação em reimportação. Contatos manuais sem identidade vinculada não são automaticamente fundidos; corrida entre emissão e revogação e resolução de holds de registro ainda requerem revisão. |
| R54 | Manifesto de importação, hash do conteúdo normalizado, contagem inválida e duplicada; mantém originais, não quarentena física nem mapa completo de identidade. |
| R55 | Cache local por passagem, modelo/revisão e checksum; remove IDs excluídos ao reconstruir. Não há promoção transacional conjunta NPZ/manifesto/PG; mismatch falha fechado. |
| R56–R57 | Eventos explicitamente confirmados, idempotência e tabela normalizada, coorte SQL de resposta por canal. Sem atribuição causal, funil completo ou rótulo de conversão inferido. Replays concorrentes podem retornar conflito, cliente deve recarregar. |
| R58 | Score heurístico legado preservado; diagnóstico apresenta cobertura de inventário e critérios explicáveis. Não foi treinado classificador/score de conversão. |
| R59–R60 | Trace/status/tempo sem texto em discovery/router; gate lexical congelado, integridade do corpus e CI de contratos. Observabilidade abrangente, testes independentes e RAG Triad humano pendentes. |
| R61 | Bootstrap aditivo schema 9; backup/restore sintético SQLite; perfil E5 opcional; CI PostgreSQL adicionado, não executado localmente. |
| R62–R63 | Inventário, mensagens editáveis, próximo passo, fontes, corpus/status, eventos e métricas na UI. Guardrails existentes + prechecks; não se promete defesa universal nem abertura real de WhatsApp/Instagram. |
| R64–R69 | Inventário de 8 dimensões, fonte/data, existência vs adequação, prioridade selecionada, problema/impacto/mudança/prontidão e síntese. Perguntas sequenciais adaptativas sem LLM obrigatório. Recomendações proporcionais a escopo aprovado, rascunho revisável, accounting apenas interesse declarado. Escopos pendentes não ativados. |

## Evidência local
- 66 testes unitários/API aprovados localmente (56 legados preservados + 10 novos casos/subcasos de contrato sintéticos em tests/test_adaptive_sales.py). Ruff check/format aprovados. Integridade de referências: 60 cards comerciais, 32 branding; nenhum aprovado artificialmente.
- Benchmark lexical 50 exemplos existentes: baseline Hit@5 42/50 (84%), recall médio 52%, MRR 0,6813, nDCG 0,5062. Decomposição e MMR: 42/50, recall 53%, MRR 0,6630. Baseline permanece padrão. Não é benchmark independente ou medição de conversão.
- Qualidade de front-end: lint, typecheck, build executados; E2E Chromium tentado, binário instalado no PATH ausente e download do browser bloqueado neste ambiente. A suíte E2E foi ampliada, mas precisa rodar no CI.
- Docker e servidor PostgreSQL ausentes; perfil Compose, integração PG real, restore PG, carga e avaliação híbrida com modelo real ainda exigem execução. Teste de cache vetorial usa mock determinístico apenas.
- Sem alteração a registros de CNPJ, corpus comercial/branding ou preços. Sem envio externo, credenciais, integração paga ou publicação automática de dados privados.

## Antes do piloto
Revisar corpus e escopos individualmente; completar identidade/concorrência/retention,
autorizar profissional contábil/parceria (se aplicável), testar PG/backup/restore,
carga, E2E, conjunto de avaliação humano independente e revisar ameaça/segurança.
Não tratar aprovação de PR como aprovação do negócio.
