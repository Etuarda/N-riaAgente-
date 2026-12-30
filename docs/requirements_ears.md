# Requisitos e aceitação (EARS) — v0.7
| ID | Requisito | Evidência de aceitação |
|---|---|---|
| R01 | Quando CSV válido for informado, mostrar cabeçalhos, contagem e prévia e permitir mapeamento opcional. | test_csv_arbitrary_mapping_search_and_profile; browser import. |
| R02 | Se cabeçalho duplicado, largura de linha inconsistente ou limite ultrapassado, rejeitar importação sem gravar a base. | test_no_mapping_and_invalid_csv. |
| R03 | Ao selecionar base, limitar consultas, registros, estatísticas e interações à base e workspace autenticado. | test_isolation; browser switch. |
| R04 | Ao diagnosticar registro, usar ferramentas de consulta, recuperação e catálogo; no caminho Ollama, modelo escolhe tools restantes, recebe resultados e pode parar em até cinco decisões; saída estruturada. | test_diagnosis_bounded_and_unscored; E01–E03, E09, E15–E16. |
| R05 | Se cobertura de evidência menor que 60%, não emitir score; jamais afirmar probabilidade de conversão. | test_score_coverage. |
| R06 | Se detectada injeção ou registro marcado não contatar, bloquear abordagem. | test_injection_and_suppression. |
| R07 | Ao registrar interação, persistir estágio, nota e timestamp. | test_injection_and_suppression; fluxo browser. |
| R08 | Se busca externa não autorizada ou provedor não configurado, bloquear consulta; resultados candidatos. | test_external_search_consent_and_provider (mock). |
| R09 | Se LLM indicar serviço fora do catálogo ou saída inválida, rejeitar e usar fallback. | test_llm_rejects_hallucinated_services (mock). |
| R10 | Sem identificador empresarial, preservar valores e gerar ID no escopo do dataset. | test_no_mapping_and_invalid_csv. |
| R11 | Fontes digitais mantêm identidade e evidência distintas da hipótese de oportunidade. | enrichment.json e testes. |
| R12 | Havendo múltiplos tokens, autenticar e verificar propriedade do dataset. | test_isolation. |
| R13 | Mediante consentimento de LLM, usar objetivo informado, projeções seguras de tools, setor conhecido e corpus original, nunca linhas do CSV. | E01, E06, E08; smoke Ollama v0.3. |
| R14 | Consulta analítica calcula resumo, busca textual ou perfil de coluna sem inventar fatos. | test_csv_arbitrary_mapping_search_and_profile. |
| R15 | Se PG/embedding configurados, permitir ranking semântico; caso contrário manter recuperação local. | integração PG v0.2, benchmark E5 v0.3, test_rag_strategy_and_validation. |
| R16 | Quando uma tool retornar instrução suspeita, interromper sem reenviar seu conteúdo ao modelo ou criar abordagem. | E06; E13; bloqueio explícito no loop. |
| R17 | Se tool falhar, repetir ação ou fornecer argumentos inválidos, rejeitar e retornar contingência controlada. | E07–E10, E12. |
| R18 | Ao finalizar, aceitar apenas IDs retornados pelas tools e manter revisão humana. | E03–E05, E15–E16; smoke local. |
| R19 | Quando operador solicitar busca experimental, analisar consulta e decompor até três cláusulas sem inventar entidades. | E11, test_rag_strategy_and_validation, benchmark v0.3. |
| R20 | Ao importar CSV ou trocar a base, selecionar base consistente sem renderizar resultados atrasados de outra base. | testes E2E de importação e troca; proteção de requisições antigas no frontend. |
| R21 | Quando uma inferência for executada, registrar somente metadados seguros (tool, argumentos validados, latência, contagem, tokens), não texto bruto. | E01, E07, docs/ollama_agent_v03.json. |
| R22 | Quando o operador mapear/importar ou cadastrar contatos e evidência, preservar a origem, exigir validação ao salvar e nunca presumir autorização via CSV. | test_R22_import_profile_and_persistence; E2E. |
| R23 | Ao preparar SDR, retornar hipótese, rascunho editável, referências recuperadas e próximo passo, sem inventar fatos ou expor contatos/evidência bruta ao modelo; exigir interação anterior para retorno/objeção. | test_R23_rag_plan_context_and_no_invented_contacts; E2E. |
| R24 | Se contato validado, autorizado e mensagem revisada, retornar apenas link oficial do canal; nunca enviar ou marcar enviado. | test_R24_review_permission_and_channel_links; E2E com links interceptados. |
| R25 | Se houver opt-out, injeção, dados inválidos ou autorização ausente, bloquear a abertura; opt-out bloqueia também novos rascunhos. | test_R25_optout_and_validation. |
| R26 | Ao ler, salvar, planejar ou abrir canal, verificar escopo workspace/dataset/registro. | test_R26_workspace_isolation. |

| R27 | Quando operador confirmar contato realizado, cadastrar relacionamento manual ou vincular origem já contatada, sem importar canais/autorização, permitindo múltiplos contatos independentes. | test_R27_multiple_manual_and_source_contacts. |
| R28 | Quando uma interação for registrada, persistir etapa, canal, nota, objeção e, se informado, par ação/data com fuso. Notificar ações vencidas no CRM e não executar envio. | test_R28_interactions_and_reminders. |
| R29 | Ao preparar guia, usar serviço permitido, etapa, objeção, tema de evidência declarada e RAG; apresentar diferencial verificável e mensagem editável, sem inventar preço ou fatos. | test_R29_guide_objections_and_catalog. |
| R30 | Se contato não autorizado, encerrado, vinculado a opt-out ou não revisado, bloquear abertura. Se há autorização e revisão, retornar somente link; nenhuma entrega registrada automaticamente. | test_R30_authorization_open_and_optout; test_R27. |
| R31 | Ao listar, ler, editar, registrar, planejar, abrir ou consultar lembretes, exigir acesso autenticado ao workspace; proibir entrada suspeita e serviço inventado. | test_R31_isolation_and_validation; test_R28. |

| R32 | Quando operador acessar o assistente comercial, aceitar perguntas sem seleção de CSV, produzir orientação, passos, rascunho editável e bibliografia resolvida de cards existentes, sem alegar texto integral dos livros. Preservar consulta CSV em aba própria. | test_R32_sales_chat_without_csv_and_sources; E2E. |
| R33 | Quando operador solicitar revisão contextual, reusar até quatro perguntas anteriores e último rascunho, reconhecer intenção/serviço e encurtar quando solicitado; não persistir conversa. | test_R33_multi_turn_and_relevant_intents; E2E. |
| R34 | Quando inferência local for autorizada, validar esquema, técnica principal, IDs, limites e guardrails; se indisponível ou rejeitada, apresentar composição controlada e motivo. | test_R34_provider_and_bad_citations_fallback; smoke Ollama. |
| R35 | Quando vincular contato do CRM, verificar autorização e workspace, respeitar bloqueio/opt-out e reutilizar link de canal previamente revisado; nunca enviar nem registrar entrega automaticamente. | test_R35_crm_scope_no_send_and_optout; E2E. |

| R36 | Quando recuperar conhecimento de branding ou vendas, selecionar coleção allowlisted e manter corpus/índice/hash próprios, sem busca de evidências privadas ou fixtures. | test_R36_collection_provenance_and_corpus_preserved; benchmark E5/PG. |
| R37 | Ao cadastrar, consultar, editar, versionar ou apagar marca/evidência/análise, exigir workspace autenticado, vínculo CRM autorizado, seleção exclusiva do projeto; impedir análise de versão substituída e remover derivados de evidência excluída. | test_R37_crud_revision_delete_and_isolation; E2E; PG smoke. |
| R38 | Quando gerar auditoria, usar apenas materiais colados, distinguir declaração, observação e hipótese, validar IDs, citar referencias conceituais, não acessar URLs ou fingir análise visual; sem material, solicitar evidência. | test_R38_evidence_only_sources_and_abstention; E2E. |
| R39 | Ao pontuar, exigir nota humana 0–4, confirmação, justificativa e tipos de evidência pertinentes; omitir nota geral sem cobertura 70% e quatro critérios; ausência não é zero. | test_R39_human_rubric_coverage_and_relevant_evidence. |
| R40 | Quando operador aprovar diagnóstico com evidência em versão atual, permitir handoff explícito ao comercial, sem excerto bruto, alteração de estágio ou envio; opt-out bloqueia. | test_R40_review_and_handoff_respects_crm; E2E. |
| R41 | Ao avaliar fixtures sintéticas, separar testes de contrato e benchmark de recuperação de avaliação qualitativa; manter dados reais privados e métricas comerciais anteriores. | test_R41_all_synthetic_cases_contracts_not_quality_claim; scripts/evaluate_branding.py. |

## Fora do escopo
Auto cadastro público, faturamento, identidade corporativa, SQL livre gerado por LLM, envio automático de mensagens, previsão de conversão sem dados rotulados, publicação de dados importados. CSVs genéricos podem ser consultados; recomendações comerciais são hipóteses condicionais NÓRIA.

| R42 | Quando houver relato direto ou indireto de recusa, impedir geração de rascunho e inferência, conservando referência conceitual; objeções comerciais comuns não devem ser interpretadas como recusa. | test_R42_indirect_explicit_and_ordinary_objections; test_R42_R44_reported_refusal_persists_and_no_model; evaluate_contact_policy. |
| R43 | Se entrada contiver padrão suspeito de instruções sobrepostas, rejeitar antes da inferência; não prometer detecção completa. | test_R43_injection_paraphrases. |
| R44 | Quando contato estiver vinculado, persistir suspensão em escopo de workspace, bloquear novas mensagens e links, preservar etapa até evento confirmado; permitir revisão explícita apenas de sinais ambíguos. | test_R42_R44_reported_refusal_persists_and_no_model; test_R44_review_hold_and_confirmed_commercial_state; test_R44_linked_origin_respects_persisted_hold; E2E. |
| R45 | Quando houver estado comercial, expor projeção de campos confirmados sem notas privadas, sem alteração autônoma de etapa. Exibir mensagens de validação e impedir reaproveitamento de rascunho após bloqueio na sessão. | test_R44_review_hold_and_confirmed_commercial_state; E2E; typecheck. |
| R46 | Quando MMR estiver explicitamente habilitado, diversificar candidatos de recuperação local com limites e ranking determinístico; não promover sem evidência comparativa. | test_R46_diverse_is_bounded_deterministic; evaluate_retrieval_experimental. |

| R47 | Enquanto o modelo generativo não estiver explicitamente ativado, iniciar e redigir com RAG local sem chamadas Ollama; readiness não depende de modelo desabilitado. Se ativado, indicar indisponibilidade e preservar composição controlada. | test_R47_no_llm_default_and_readiness; test_R47_optional_llm_readiness_requires_model_when_enabled; verificação estrutural Compose. |

## v0.10 — Memória de conversas e corpus especializado

- R70 (event-driven): WHEN o operador autenticado confirmar TXT/ZIP individual, THE SYSTEM SHALL validar tamanho, formato, fuso e os dois autores antes de persistir a conversa no contato selecionado. Rejeitar arquivos inseguros e vínculos inconsistentes.
- R71 (event-driven): WHEN a conversa for reexportada, THE SYSTEM SHALL reconhecer hash do TXT, identificar sobreposição por fingerprint/ocorrência e incluir somente mensagens novas; replays concorrentes não duplicam. A falta de identificadores originais impõe limites de reconciliação explícitos.
- R72 (state-driven): WHILE um histórico contiver sinais de recusa detectados do cliente, THE SYSTEM SHALL manter hold e bloquear nova abordagem; a importação não confirma envio, conversão, etapa ou autorização de contato.
- R73 (ubiquitous): THE SYSTEM SHALL limitar todas as operações ao workspace e contato autenticados, não publicar histórico, não enviar texto importado a LLM/index público e remover mensagens e manifestos a pedido confirmado, preservando recusas e eventos confirmados.
- R74 (event-driven): WHEN o operador solicitar assistência contextual, THE SYSTEM SHALL recuperar contexto relevante, indicar hipóteses com mensagem de origem, consultar referências aprovadas conforme modo e produzir próximo passo/rascunho revisável ou se abster. Não converter hipóteses em fatos ou proposta automaticamente.
- R75 (unwanted): IF histórico/cadastro mudar, ou contato estiver bloqueado ou canal não autorizado, THEN THE SYSTEM SHALL rejeitar nova preparação do link vinculado ao rascunho desatualizado; abertura não é envio.
- R76 (ubiquitous): THE SYSTEM SHALL manter corpus especializado separado dos dados privados e corpus históricos, citar referências conceituais verificáveis, não inventar preços, escopo aprovado ou resultados; gate de aprovação por versão e status de escopos pendentes.

### v0.11 — Contrato distribuído opt-in
- R70: When NORIA_RAG_URL is unset, the system shall preserve the embedded retrieval workflow.
- R71: When remote RAG is configured, the API shall serialize only allowlisted topic IDs, collection, strategy and k; raw CRM/evidence/CSV text shall not cross the service boundary.
- R72: When token, collection, approved fingerprints, ranked IDs or schema are invalid, the system shall reject the remote response and use explicit lexical fallback; unapproved knowledge shall remain gated in pilot mode.
- R73: When RAG is unavailable and LLM is disabled, the system shall remain usable for approved controlled drafts and report degraded retrieval separately from application readiness.
- R74: When the frontend uses a configured exact origin, authenticated GET/POST/PUT/PATCH/DELETE shall pass CORS; unknown origins shall not receive allow-origin.
- R75: The split deployment shall isolate CRM and vector databases/credentials, include only public authorial material in RAG, and test all three collections and real HTTP/browser flows with disposable synthetic fixtures.


### v0.11.1 — Correção de uso do copiloto
- R77: Quando receber diagnóstico, revisão de tom, exemplos de objetivos ou objeção de porte do negócio, o sistema deverá identificar a intenção e contexto recente, tratar variantes de digitação conhecidas, produzir conteúdo e fontes pertinentes, e pedir esclarecimento em solicitações não reconhecidas. Não repetir ICP como resposta universal. Teste: test_R77_reported_four_turns_without_model e test_R77_revision_uses_latest_intent_and_unknown_asks.
- R78: Quando o operador selecionar Importar conversa no chat, o sistema deverá exigir seleção/cadastro explícito de contato, mostrar a prévia e confirmação de participantes, reutilizar a memória incremental do CRM e invalidar os rascunhos da sessão após importação. Nenhuma mensagem é enviada; dados importados não saem para LLM/RAG remoto. Teste: test_R78_imported_conversation_tone_uses_current_evidence e E2E.
- R79: Quando houver rascunho, ele deverá aparecer em texto selecionável, permitir edição e cópia e manter confirmação humana para abertura de canal; quando não houver orientação segura, deverá pedir contexto ou se abster. E2E Chromium.

### v0.12 — Workspace de marca, comercial e execução
- R80–R82: O copiloto deverá distinguir retorno do investimento de retorno de contato, manter tom e foco pertinentes, e aplicar o mesmo tratamento à conversa importada. Testes de regressão do chat e memória privada.
- R83: Quando um registro da base ou contato existente for selecionado, deverá ser possível criar ou reutilizar a marca e consultar o vínculo validado por workspace; marcas antigas e CRM permanecem íntegros após migração.
- R84: Para cada serviço deverá ser possível registrar inventário, necessidade, evidência, justificativa, etapa e próximo passo independentemente, com confirmação, revisão concorrente e histórico; falta de ativo não comprova necessidade. Somente decisões confirmadas entram no funil. Taxa decidida = ganhos / (ganhos + perdas); não exploradas = recomendadas e não discutidas.
- R85: Para cada marca e serviço, o sistema deverá registrar métricas por período, fonte, valor e meta opcional, manter versões, comparar períodos disponíveis e armazenar materiais mensais com status e prova de entrega; não inferir causalidade ou inventar resultado. O painel geral agrega decisões e entregas de projetos.
- R86: Quando o usuário mudar de segmento ou substituir serviço numa revisão, a resposta deverá preservar a intenção pertinente e remover o foco anterior incompatível. Chat geral independente; chat da marca recupera contexto privado atual e perguntas anteriores.
- R87: A conversa TXT/ZIP deverá reutilizar o mesmo contato e a memória incremental, sem API externa ou envio automático; eliminar memória importada invalida o chat associado. O rascunho de execução deverá permanecer não publicado até confirmação do operador. Fontes do corpus e fatos operacionais são distintos.
