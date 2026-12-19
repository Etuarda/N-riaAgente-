# Requisitos e aceitação (EARS) — v0.3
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

## Fora do escopo
Auto cadastro público, faturamento, identidade corporativa, SQL livre gerado por LLM, envio automático de mensagens, previsão de conversão sem dados rotulados, publicação de dados importados. CSVs genéricos podem ser consultados; recomendações comerciais são hipóteses condicionais NÓRIA.
