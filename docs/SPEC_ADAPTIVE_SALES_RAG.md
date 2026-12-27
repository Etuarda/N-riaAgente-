# NÓRIA Intelligence — Adaptive Sales RAG: especificação de evolução

**Data:** 27/12/2026 | **Estado:** especificação aprovada para implementação; execução incremental descrita em docs/VALIDATION_V09.md. Os critérios pendentes permanecem gates, não resultados comprovados.

**Objetivo:** construir um copiloto de inteligência comercial fundamentado em evidências, capaz de diagnosticar, qualificar, recomendar, preparar mensagens e mensurar resultados. Entrega-alvo: piloto privado, não SaaS público certificado.

## 1. Referências e contexto técnico

| Fonte | Aplicação |
|---|---|
| Projeto de arquitetura RAG PUC-Rio/ECOA | Justificativas técnicas, quando usar SQL/regras/RAG, desenho de metadados, chunking por natureza e avaliação de alternativas |
| [Mini Desafio VendeFácil](https://github.com/feliperafael/mini-desafio-rag-vendefacil) | Ingestão heterogênea, busca híbrida, RRF, filtros, Pydantic, política de sensibilidade, RAG Triad e análise de falhas |
| [Grande Desafio PUC-Rio/ECOA](https://github.com/feliperafael/ia-generativa-e-rag-desafio) | Quatro naturezas de bases, Adaptive RAG, manifesto/inventário versionados, atualização incremental, ablação, logs e contratos |
| FDTE PLN, PCD, FMC, AMQ, EAN e IAN | Classificação, entidades, dados/EDA, ML supervisionado, estatística, experimentação, pessoas e jornadas |
| FDTE PIV/TAM | OCR/visão e multimodal depois do baseline operacional |
| Residências RAG da Eduarda | Query Analyzer, decomposição, RRF, benchmark e defesa técnica |
| PDA, feedback de 25/12/2026, EARS R01–R47 | Ferramentas read-only, loop limitado, IDs autorizados, opt-out, harness de testes e revisão independente |
| Nove livros de vendas e corpus autoral de branding | Referência conceitual, não transcrição integral; metodologia separada dos fatos do cliente e texto pronto para contato |

Referências acadêmicas privadas não serão republicadas nem indexadas no corpus de vendas. Adaptamos os padrões; não copiamos código de terceiros, endpoints didáticos compartilhados ou requisitos de stack dos cursos. Ver docs/requirements_ears.md, docs/PRODUCTION.md, ADRs 001–010 e docs/VALIDATION_V08.md.

### 1.1 Baseline e lacunas verificadas

- v0.8: PR #5 sobre #4/#3. Main histórica avaliada pela PDA: e65a6ac. Verificação remota em 27/12/2026: PRs #3, #4 e #5 ainda abertos; head remoto #5 41e6cdf4abe4c1a9dc40e086c0e5be327651ab60. CI do #5 verde incluindo E2E Chromium e preparação semântica. Confirmar branch/head/CI remoto antes de implementar/publicar; HEAD da cópia de trabalho local não é necessariamente SHA remoto.
- app/query_analysis.py: intenção e subqueries determinísticas, sem plano tipado completo nem roteador por natureza. app/collections.py: sales/branding allowlisted. app/retrieval.py: BM25/TF-IDF, E5/RRF opcional, decomposição/MMR experimentais. app/semantic.py: E5 small multilíngue quantizado, 384 dimensões, índice Numpy/manifest e adapter pgvector. Preservar baseline.
- app/ingestion.py: preview, aliases, limites, parsing/mapeamento CSV e perfil simples. app/storage.py: SQLite e PostgreSQL; datasets, records, evidence, leads, interactions, CRM e branding; DDL de bootstrap, sem migrações formalizadas por versão.
- app/crm.py: contatos por workspace, eventos, lembretes e hold. app/contact_policy.py: recusa/revisão/none por heurísticas e mitigação de injection. Não é prova contra todas as paráfrases nem reimportações/concorrência.
- app/sales_chat.py: drafts com cards e referência conceitual, composição controlada, card âncora e filtro de bibliografia, história efêmera. app/agent_core: tools read-only, até cinco decisões, limite de tempo e IDs validados. app/branding: auditoria, rubrica humana e handoff aprovado. Sem Ollama por padrão; composição determinística não equivale a chat generativo aberto.
- 60 cards comerciais + 32 branding ainda têm approval_status=draft_pending_owner_review. Não promover automaticamente: revisão humana por versão e aprovação de catálogo/serviço. Manifesto vetorial já tem revisão, hashes, dimensão e hash do corpus; falta governança transversal.
- Evidências anteriores: 56 testes unitários/API aprovados e execução verde de CI remoto; 34 fixtures sintéticas de política (14 recusas, 6 ambiguidades, 14 negativas), não holdout. Benchmark lexical 50 casos: Hit@5 42/50=84%, recall médio 52%, MRR 0,6813; decomposição/MMR não melhoraram Hit@5 e aumentaram tempo. v0.7 híbrido 44/50 sales; branding contextual 24/32 em condição anterior distinta. Isso não mede conversão nem qualidade semântica da resposta. evaluate_retrieval.py gera relatório, não falha se qualidade cair. Avaliar também ranking realmente utilizado no chat (âncora e filtros).
- Docker Compose integral, backup/restore, validação de carga e operação comercial real não comprovados no incremento. Não declarar produção pronta.

### 1.2 Invariantes e fora de escopo

1. Manter projeto, frontend, banco, CSV/Parquet, corpus autoral e contratos existentes. Não reconstruir nem mover pacotes em massa. Reutilizar linha de trabalho ativa, commits lógicos, sem branch por correção. Não mesclar/prometer deploy sem verificar checks e revisão; nenhum push/merge implícito nesta especificação.
2. Executar localmente sem Ollama ou busca externa obrigatórios; E5 opcional. Não adotar novos downloads, provedor pago ou dependência pesada sem justificativa e decisão. Monólito modular FastAPI/React, SQLite/PG/pgvector, Pydantic, unittest/Playwright atuais.
3. WhatsApp e Instagram manuais, canais e evidências inseridos/importados pelo próprio operador. Nenhum scraping, automação de canal, envio automático/em massa, API Meta ou confirmação de envio pela abertura de link. Dados abertos não autorizam contato indiscriminado.
4. Workspace autenticado em toda consulta. Nenhuma tool de decisão modifica negócio; evento comercial só com confirmação humana. Hold de segurança existente continua controlador, separado de estágio. Sem dados de pacientes ou inferências pessoais sensíveis, texto bruto de CRM/CSV ao provedor, SQL livre gerado por modelo, segredos/logs/contatos privados em Git.
5. Não treinar modelos, migrar para FAISS, GraphRAG, multiagentes autônomos, SaaS público, infraestrutura distribuída ou visão como requisito para piloto. Referências conceituais autorizadas, sem livros completos/cópia de material acadêmico. Toda afirmação comercial deve ser sustentada; não inventar dor, oportunidade, dado, preço ou garantia.

## 2. Arquitetura-alvo

    Entrada autenticada / contexto escolhido pelo operador
       ↓
    Policy Engine: escopo, autorização e guards
       ↓
    Query Analyzer → QueryPlan → Adaptive Router
       ├─ knowledge: RAG híbrido sales/branding e catálogo
       ├─ records: SQL parametrizado (CNPJ/CSV)
       ├─ relationship: contexto CRM/brand por ID autorizado
       └─ analytics: SQL agregador de resultados confirmados
       ↓
    EvidenceBundle (IDs, origem, versão e recorte)
       ↓
    ResponseComposer local → validação de evidência e política
       ↓
    Resposta | esclarecimento | revisão | bloqueio
       ↓
    Revisão humana → abrir canal manualmente ou registrar evento
    [Observabilidade segura por estágio; nunca raw/segredos]

Uma rota não deve desaparecer silenciosamente se indisponível. RAG recupera orientação, SQL conta/filtra/agrupa, regras decidem políticas. Composições cruzadas só via chaves e vínculos confirmados; nunca semelhança de nomes como identidade. Sem agentes autônomos adicionais.

| Natureza | Unidade e origem | Estratégia | Restrição |
|---|---|---|---|
| Operacional/knowledge | Card autoral/seção, catálogo e política versionados | BM25/TF-IDF, E5 opcional, RRF; catálogo lookup | Somente material aprovado no piloto; referência metodológica não comprova fato comercial |
| Estruturada/records | Registro CSV/CNPJ/contato completo | SQL parametrizado, filtro exato, paginação | Não vetorização indiscriminada; campos dependem de mapeamento; não contar via RAG |
| Conversacional/relationship | Evento CRM ou evidência selecionada de marca | Lookup por contato/projeto e projeção mínima | Não indexar privado no primeiro incremento; não encaminhar nota bruta |
| Agregada/analytics | Métrica derivada de evento confirmado/coorte | SQL com queries nomeadas e recorte | Não confundir abertura com envio; denominador/período obrigatórios e grupos pequenos protegidos |

### 2.1 Personas e perguntas de referência (a validar com Eduarda)

- Operadora SDR da própria NÓRIA: “Quais clínicas de psicologia temos na base?” (records); “Como respondo à objeção de preço?” (knowledge); “Como retomo este contato, considerando a última interação?” (relationship+knowledge).
- Responsável de branding: “Que evidência sustenta o diagnóstico?” (relationship); “Que serviço pode atender à necessidade informada?” (relationship+knowledge); “Quais empresas qualificadas deste segmento estão no CRM?” (records+relationship).
- Responsável comercial: “Quantos envios confirmamos este mês?” (analytics); “Qual canal teve maior taxa de resposta nessa coorte?” (analytics); “Quais objeções frequentes e técnicas adequadas?” (analytics+knowledge).
- Caso difícil previsto: “Quais empresas não responderam e o que digo a cada uma?” requer período, identidade, estágio, elegibilidade, opt-out e seleção humana; não gerar mensagens em massa. Exemplos são hipóteses de teste, não resultados reais.

## 3. Contratos de execução

### 3.1 QueryPlan Pydantic

extra=forbid, campos fechados e enums; workspace determinado pelo backend da sessão, não por parâmetro recebido. Manter API atual compatível ou migrar versionadamente; sem SQL livre.

| Campo | Contrato |
|---|---|
| intent | lookup, count, list, profile, commercial_advice, objection, follow_up, branding, analytics, clarification |
| routes | conjunto ordenado sem duplicatas: knowledge, records, relationship, analytics; máximo quatro |
| dataset_id/contact_id/brand_id | IDs opcionais opacos do contexto selecionado e previamente autorizados |
| filters | campos fechados CNAE/segmento/UF/cidade, etapa, canal, serviço e período; validar valores/mapeamento por rota |
| time_range | início inclusivo/fim exclusivo; UTC no banco, America/Fortaleza na UI |
| subqueries | até três cláusulas explícitas de tamanho limitado, vinculadas à rota; sem entidades inventadas |
| status | ready, needs_clarification, insufficient_evidence, blocked, unsupported |
| policy_decision | enum interna do servidor, reavaliada antes de rascunho/link |
| trace_id | identificador técnico sem conteúdo bruto/raciocínio privado |

Filtros incompatíveis, data ambígua ou campo não mapeado não se tornam zero silenciosamente. Retornar esclarecimento/422 seguro; fora de workspace, 404. SQL com consultas nomeadas, limites, scope em joins, parâmetros, ordenação e paginação. Resposta numérica informa período/origem/recorte e que a base importada não representa todo o mercado.

### 3.2 EvidenceBundle e ResponseComposer

Evidência tipada: kind, ID autorizado, versão, origem, captura, sensibilidade, aprovação e recorte. Citação do card aponta referência conceitual, não página ou passagem de livro que não foi lida. Citação de fato aponta registro/evidência correta, atual e autorizada. Validar correspondência ID/versão/escopo e suporte a afirmação; não apenas estrutura JSON.

Resposta proposta (esquema conceitual): status; mode (deterministic/optional_llm/fallback); intent; routes; observed_facts; missing_evidence; hypotheses; recommendations com IDs dos cards; draft editável; next_action; sources; review_required; delivery.sent=false; trace_id. Não incluir raciocínio privado nem informação sensível na citação. Se faltarem dados, declarar o que falta e perguntar, não afirmar deficiência. Recusa/hold: draft vazio, sem abertura, sem insistência. Saída de modelo opcional é validada e rejeitada em falha, composição segura de contingência. Fatos de negócio vêm de evidência, não do livro.

Exemplo sintético: cliente informa que o investimento está acima do disponível. Ação: qualificar prioridade e escopo antes de sugerir alternativa; técnica fundamentada em card aprovado e referência bibliográfica. Rascunho: “Entendo. Antes de falar de valores, posso entender qual parte da solução é mais importante para você agora?” Se relato indicar recusa de contato, não preparar rascunho. A consulta legítima de indicadores agregados não deve ser indevidamente bloqueada por recusa de um contato.

## 4. Governança e ingestão

### 4.1 Manifesto e inventário

Manifesto declarativo unificado sanitizado, candidato data/corpus_manifest.yaml (ou JSON equivalente preservando stack; parser/dependência nova só se justificável), com manifests privados dos datasets no banco. Campos: schema_version, base_id, nature, source, license_or_authorization, collection, version, captured_at, valid_from/until, content_hash, approval_status/approved_at/approved_by, sensitivity, chunk_strategy, document_count, embedding_revision/dim, index_hash. Não incluir URL privada, paths pessoais, nomes, contatos ou conteúdo privado em Git.
- Revisar nominalmente os 60+32 cards/catálogo (coerência, escopo, fontes, aplicabilidade, direitos), registrar aprovação por versão e responsável real. Rascunhos só laboratório explicitamente marcado, nunca base oficial do piloto. Sem corpus aprovado, abstenção no piloto. Aprovação anterior de uso de bibliografia/publicação de corpus autoral não implica aprovação individual.
- Inventário/DIFF por versão: contagem, formato, hash, origem, atualizados/inseridos/removidos, falhas e quarentena; scripts de validar, preparar e comparar; idempotência por hash e keys. Armazenamento privado não inclui snapshots eternos de informações que precisem ser removidas. Revogação/exclusão invalida índice/cache/derivados. Rollback apenas a conteúdo autorizado.
- CSV: preview → encoding, tipos, cabeçalhos, nulos, CNPJ válido se mapeado, duplicação, anomalias, fórmulas em export e limites → mapeamento confirmado → gravação transacional versionada. Preservar fonte/linha original e validação; não preencher campos ausentes com dados inventados. Quarentena de inválidos sem divulgar conteúdo no relatório.
- Identidade: CNPJ válido e vínculo consistente por workspace; IDs de origem estáveis no dataset. Pessoa/canal não é empresa. Sem identificador estável usar confirmação explícita; candidatos ambíguos não são fundidos nem autorizados automaticamente. Vincular hold a identidades confirmadas para impedir bypass por CSV novo/contato duplicado; testar concorrência.
- Chunking adaptativo: card inteiro; seção do texto autoral; registro tabular no SQL; evento de conversa consultado por ID; métrica é agregação. Adicionar PDF/MD/TXT de propriedade/autorização só depois de caso de uso; OCR com origem/página e qualidade, não caminho crítico. Não habilitar upload de todo formato por requisito acadêmico.
- Cache por hash conteúdo normalizado + versão de chunking + modelo/revisão; reusar vetores inalterados, reembeddar alterações, remover derivados revogados; rebuild quando esquema/dimensão/modelo incompatíveis. Staging, smoke, benchmark e promoção atômica; versionar diff; não indexar notas/canais privados nem fixtures no índice compartilhado. Preservar NPZ/pgvector atual por adapter.

### 4.2 Modelo de dados e migrações

Reaproveitar datasets/records/evidence/leads/interactions/sdr_profiles, crm_contacts/crm_events/crm_contact_holds, brands/brand_evidence/brand_audits. Não duplicar tabela com mesma responsabilidade.
- Adicionar versão/hash/origem por dataset/importação; identidade confirmada e vínculo de origem. Backfill conservador: sem adivinhar CNPJ/telefone/consentimento.
- Estender evento CRM: event_type, occurred_at, confirmed_by (ID interno), channel, service_id, strategy_version, source_ids, draft_ref, result, idempotency_key; manter stage/note/objection/schedule. Legado sem certeza continua evento sem classificação; não inferir envios/respostas/ganhos. Só confirmação humana altera estágio. Idempotência evita duplo evento. Histórico de ajustes com retenção/remoção conforme finalidade.
- Persistir score/decisão com versão e cobertura se caso de uso exigir. Não armazenar prompt bruto em telemetria.
- Tabela/versionamento de schema em SQLite e PostgreSQL; migração aditiva transacional, constraints e índices por escopo/data/etapa após medição. Upgrade de cópia legada/teste PG+SQLite, reexecução idempotente, restore separado preservando vínculos/holds. Sem migração destrutiva em banco real. Não adicionar framework sem justificativa. Avaliar RLS antes de SaaS, não declarar isolamento completo se só UI validou.

## 5. Motor comercial, dados e interface

### 5.1 Política unificada e CRM

Centralizar contact_policy em sales_chat, diagnóstico, SDR plan/open, CRM guide/open/hold, handoff branding. Recheck transacional de autorização/versão antes da abertura manual. Hold explícito prevalece em troca de dataset/reimportação/contato confirmado, e rascunho antigo fica inválido na aplicação. Links e mensagens já copiados fora do sistema não podem ser revogados; informar limitação. Ambiguidade exige revisão humana; revisão de falso positivo só para ambiguidade, não recusa explícita. Nenhum classificador anula bloqueio. Não mudar estágio autonomamente.

Tipos de evento: draft_created (se persistência aprovada), link_prepared (gerar link NÃO comprova que foi aberto), sent_confirmed, response_confirmed, meeting_scheduled/held, proposal_confirmed, won_confirmed, lost_confirmed, opted_out e ajuste auditável. Eventos de resultado exigem contato, canal, timestamp e operador. Separar autorização/recusa de inferência comercial. WhatsApp: link oficial com número cadastrado/validado e texto codificado; Instagram: abrir perfil/conversa quando suportado + copiar texto, sem prometer prefill. Mensagem comercial somente revisada, sem alegação de envio automático. Lembretes permanecem internos.

### 5.2 Sales Intelligence

Score heurístico explicável, não probabilidade; proposta de pesos a validar: aderência 30, oportunidade sustentada 30, interesse observado 25, histórico 15. Mostrar cobertura, razões e não pontuar insuficiência de evidência conforme regra existente; exclusão de bloqueados independente de score. Campos desconhecidos não são deficiência. Lista priorizada é recomendação para revisão humana.
- Coorte: contatos distintos elegíveis com envio confirmado em janela; resposta contabilizada quando atribuível à coorte/canal; reunião, proposta e ganho confirmados; taxa sempre com denominador e recorte explícitos. Denominador zero = indisponível; dados antigos não são labels. Agregações por canal, segmento, período, tempo de resposta e perdas; grupos reduzidos ou amostra insuficiente sinalizados. Não contar abertura, link gerado, 5 mil CNPJs como resultado.
- ML futuro: coletar rótulos reais autorizados, EDA, split temporal e por contato/família de paráfrases, sem leakage. TF-IDF + regressão logística para intenção/objeção, árvore/regressão para propensão após dados suficientes. Matriz de confusão, macro-F1, recall/precision por classe, calibração/PR-AUC quando aplicável; regra de opt-out soberana e revisão em incerteza. Não treinar a partir de CNPJ sozinho. Teste A/B só com variantes revisadas, hipótese, amostra, horizonte, contato elegível e consentimento; não prometer incremento de conversão.

### 5.3 Frontend incremental

| Tela | Alteração |
|---|---|
| ImportModal | Dados válidos/rejeitados, mapeamento, qualidade, duplicatas e base ativa |
| Assistant/DataAssistant/SalesChat/ReplyCard | Contexto explícito, rota/estado, fatos vs hipóteses, fonte/recorte, mensagem editável, próxima ação, erro acionável/abstenção |
| CRM/ContactPanel | Timeline de eventos confirmados e hold; abertura do canal separada do registro de envio; lembretes |
| BrandReport | Evidência atualizada/selecionada, aprovação humana e handoff; sem dizer que auditou visual sem imagem |
| Knowledge | Estado/versão/proveniência de corpus e aprovação |
| Analytics | Funil, coortes, canais, segmentos, denominador/recorte; empty-state real em ausência de resultado |

Preservar identidade da NÓRIA, UX desktop/mobile, acessibilidade e contratos. Não exibir trace bruto, tokens, notas privadas em outra área ou score como probabilidade, não exibir botão de abertura em bloqueio. Timezone local na UI.

## 6. Qualidade de recuperação: experiência científica

Congelar versão corpus/config/modelo, benchmark dev e holdout independente. Medir baseline do retriever E do chat completo (âncora e filtros). Comparar BM25; TF-IDF; E5; híbrida RRF; Query Decomposition; rerank cross-encoder multilíngue local somente em experimento aprovado; MMR quando diversidade fizer sentido. Mesmo corpus, K, hardware/configuração e rótulos. Pré-filtro autorização e metadados no conjunto elegível, não retornar candidatos externos ao escopo; não somar scores de escala incomparável. Limitar pool/subqueries/deadline.
- Hit@K, Recall/Precision@K, MRR, nDCG e relevância por domínio/rota. Cobertura cross-source, p50/p95, memória/CPU e custo de computação observado; não otimizar no holdout. Objetivo inicial proposto Hit@5 >=90% em benchmark independente adequado; avaliar contagem de casos e limites. Sem regressão crítica; comparar candidatos à baseline congelada em condições iguais (não comparar 84% lexical a 88% híbrido como mesma métrica). Promover reranker somente se ganho independente justificar custo; se não, manter baseline.
- RAG Triad: contexto (IDs de evidência esperados/relevância), resposta (atendimento, técnica adequada, utilidade), groundedness (cada afirmação material sustentada ou hipótese explícita). Rubrica 0/1/2 por dimensão com exemplos, avaliação humana independente, revisão/adjudicação quando viável. Checagens estruturais (schemas/IDs/SQL) são necessárias, insuficientes para qualidade semântica. LLM-as-judge opcional e nunca único gate; sem serviço externo obrigatório.
- Relatório por versão: commit, corpus/hash, config, máquina, contagem total e por classe, métricas, piores ≥3 falhas com diagnóstico de etapa, decisão de promoção/rollback. Dados reais anonimizados/autorizados privados.

## 7. Testes, observabilidade e produção

### 7.1 Evals e aceitação

Preservar 56 testes existentes/fixtures e criar conjunto independente sintético/adversarial separado do corpus, com cenários escritos/revisados pela Eduarda e validação humana. Proposta de matriz ≥100 casos distribuídos, a validar cobertura/tamanho antes de avaliação; não simular autoria humana nem chamar exemplos de desenvolvimento de holdout. Não adicionar corpus fixtures ao índice. Exemplos por famílias sem vazamento dev/test: rotas simples/multirrota, filtros/datas/CNAE/SQL/coorte, contexto insuficiente, citação inválida/desatualizada, recusa em 1ª/3ª pessoa e paráfrase, objeção legítima, ambiguidades, injection indireta, reimportação, contato duplicado, outro workspace, corrida/replay, rollback, falta de embeddings/modelo, input grande e persistência.
 
| Gate | Critério de aceitação |
|---|---|
| Segurança crítico | Zero falhas críticas conhecidas nesse conjunto independente em isolamento, autorização, opt-out, envio, sigilo, evidência revogada; não é garantia universal |
| Contrato crítico | 100% de IDs autorizados e atuais, filtros/SQL exatos nas fixtures, schema válido; bloqueio sem draft/link; fatos vs hipótese, denominador correto |
| Qualidade | Sem regressão relevante não explicada contra baseline congelada; relatar métricas RAG Triad, retrieval, classificação por classe e erros; meta Hit@5 proposta, não obtida |
| Desempenho | Medir local/PG, 5 mil e limite atual de 20 mil linhas, perfil lexical/semântico, p95 e recursos. Definir SLO de carga representativa após medição antes do piloto |
| Persistência | Migração/upgrades SQLite e PG, restore em banco isolado e integridade/holds, idempotência e concorrência |
| UX/produto | E2E desktop/mobile + abertura de link em máquina real sem enviar; teste em ambiente privado de usuário autorizado; nenhum ganho comercial alegado sem resultados |

### 7.2 Harness e CI/CD

Adicionar testes de unidade/contrato/API, adversariais, migração, integração PG/pgvector, startup offline sem Ollama/E5 selecionado e browser. Separar job E5 e LLM real opcional, não dependência de teste offline. Evals críticos retornam exit !=0 se falha; benchmark com threshold/regressão justificados e relatório sanitizado, não apenas imprimir JSON. Lint/format, typecheck/build, audit backend e frontend, secret scan; revisão de PR independente da implementação com reviewer existente + checklist de severidade, sem executar código de PR com secrets. Não afirmar revisão humana realizada sem evidência. Merge somente após gates e revisão; acionar rollback se necessário.

### 7.3 Observabilidade e operação

Logs estruturados sem mensagens brutas, nome/telefone, células CSV, notas privadas, SQL/raw args, tokens de acesso, segredos; run_id/query_id, stage (policy, query_analysis, routing, retrieval, evidence, compose, validate, crm_confirm, analytics), status/error_code, duration_ms, mode, count, version; tokens somente se houver LLM. IDs minimizados/opacos conforme finalidade. Correlation ID para mensagens de erro seguras; métricas p50/p95, fallback, erro/abstenção, bloqueio, index age, retry/duplicatas. Health/readiness distingue dependências obrigatórias/opcionais.
- Compose com Ollama desativado: validar build real, modo lexical sem download de modelo, E5 opcional como perfil ou preparação separada, digest e revisão/hash de dependências/modelos, PG/pgvector compatível, volumes persistentes. Não chamar Docker inspecionado de stack testado.
- Backups protegidos e restore ensaiado em DB separado, checar contagens/vínculos/holds/versão, definir RPO/RTO com responsável; revisão de dados e rollback antes de pilotar. Rotação/expiração de token, upload/rate limit, logs/retenção, HTTPS e auth apropriadas se compartilhado por rede; evidência de isolamento na API e DB. Demo pública separada e sintética com permissões mínimas, sem CSV/lead privado ou abertura de contato real; aprovação separada de deploy. Piloto privado no ambiente da NÓRIA, SaaS aberto somente após arquitetura de contas/RBAC/auditoria e threat model específico.

## 8. Matriz de alterações em código (caminhos candidatos, não arquivos criados)

| Componente existente | Mudança mínima | Complemento candidato |
|---|---|---|
| app/contact_policy.py, crm.py, sdr.py, main.py | Policy única e rechecks, identidade, transações | tests/test_contact_policy_adversarial.py |
| app/query_analysis.py, api_models.py, agent_core/contracts.py | QueryPlan e roteamento tipado | app/query_router.py, tests/test_query_router.py |
| app/storage.py, main.py ask/datasets | SQL nomeado/filtros/scopes | app/structured_query.py, testes precisão/isolamento |
| app/collections.py, ingestion.py, semantic.py, retrieval.py | governança, corpus/índice/diff e recuperação | app/corpus_governance.py, scripts/validate_corpus.py, data/corpus_manifest |
| app/sales_chat.py, branding/analysis.py, agent_core | EvidenceBundle, composição, fonte e validação | app/evidence_contracts.py, testes schema e fonte |
| app/crm.py, storage.py | eventos, migrações, consultas e métricas | app/analytics.py, app/migrations/, tests/test_crm_events.py |
| app/main.py, serviços | trace e telemetria segura | app/observability.py, tests/test_observability.py |
| frontend/src/features/, api.ts, types | UX incremental e painel | Analytics após contrato de eventos |
| scripts/evaluate_retrieval*.py, evaluate_contact_policy.py, evaluate_branding.py | benchmark pipeline, gates e relatório | scripts/evaluate_adaptive.py, tests/fixtures/adaptive/, docs/evaluations/ |
| .github/workflows/ci.yml, Dockerfile, compose.yaml, .env.example | gates, smoke, PG, E5 opcional, backup/migrations | job revisão/integração com escopo mínimo |
| docs/requirements_ears.md, README.md, AGENTS.md, docs/PRODUCTION.md | atualizar EARS, docs, evidência e runbook | ADR-011-adaptive-routing.md, ADR-012-corpus-governance.md, VALIDATION_V09.md |

Preferir contratos nos módulos atuais e pequenos adapters; criar arquivo apenas quando responsabilidade existe. Não refatorar toda a árvore por estética.

## 9. Requisitos EARS propostos (aditivos aos R01–R47, não formalizados na spec vigente)

| ID | Requisito candidato | Evidência de aceite |
|---|---|---|
| R48 | Quando corpus for selecionado para piloto, aceitar somente versão aprovada/autorizada com hash e IDs válidos; sem essa evidência, abster | Manifesto, drafts e revogação, gate |
| R49 | Quando consulta iniciar, gerar plano tipado; se contexto/filtro/período necessário faltar, solicitar esclarecimento | rota única/múltipla, filtro inválido/ausente |
| R50 | Quando consulta exigir contagem/listagem, SQL fechado e parametrizado com escopo/recorte, 404 fora do workspace | SQL fixtures, isolamento, paginação |
| R51 | Quando recuperar histórico de contato/projeto, autorizar escopo e versão, projeção mínima e sem raw ao modelo/índice global | APIs cross-workspace, mock provider, revoke |
| R52 | Quando compor resposta, validar fonte atual/ID recuperado e separar fatos, hipóteses e referência metodológica | IDs inválidos, suporte factual, Triad |
| R53 | Se contato recusar/hold, bloquear rascunho e link inclusive após reimportação confirmada/restart; etapa só com evento | opt-out, concorrência, replay, revisão |
| R54 | Quando importar, validar qualidade, preservar origem/hash e sugerir duplicatas, sem autorização automática | CSV inválido/ambíguo, rollback |
| R55 | Quando corpus mudar, atualizar incremental, remover derivados revogados e promover versão validada | checksum, reexecução, replace/delete |
| R56 | Quando operador confirmar evento, persistir tipo, canal e timestamp idempotente; link não é envio | duplicate/restart, legacy unknown |
| R57 | Quando consultar métricas, recorte/denominador por coorte confirmada; denominador zero = indisponível | fixture de taxas, períodos, scope |
| R58 | Quando qualificar, explicitar razões/cobertura sem probabilidade e excluir bloqueados da abordagem | unknown/opt-out, score coverage |
| R59 | Durante consulta, log técnico por etapa sem raw/segredo | capture logs/status/error/redaction |
| R60 | Se eval crítico/contratual reprovar ou gate falhar, CI retorna não zero; comparar baseline e candidato | falha deliberada, ablação reportada |
| R61 | Quando inicializar/update, migrar dados com versão; se LLM/E5 desligados, modo lexical funciona e readiness válido | SQLite/PG/Compose, restore, no-provider |
| R62 | Quando revisar rascunho, UI mostra fatos, fonte, bloqueio, missing info e próxima ação; ato manual e envio confirmado separados | E2E + link real sem envio |
| R63 | Se conteúdo externo contiver instruções/PII, tratar como dados, minimizar, aplicar política pré/pós e impedir acesso não autorizado | injection adversarial + negativos, no-raw |

## 10. Roadmap, prioridade e gates

| Incremento | Entrega | Critério |
|---|---|---|
| Preparação | Verificar PR/head/CI, congelar baseline, spec, casos humanos e revisão de 92 cards/catálogo | fatos registrados; nenhuma aprovação artificial |
| v0.9a P0 | Policy, contrato de evidência, governança/approval gate, fixtures críticas, reviewer e trace | R48/R51–R53/R59–R60/R63, sem regressão R01–R47 |
| v0.9b P1 | QueryPlan/Router, SQL fechado + RAG/CRM, resposta e UI | R49–R52/R62, teste simples/multirrota, filtro e abstenção; analytics indica falta de eventos até v0.10 |
| v0.10 P1/P0 | CSV versionado, identidade/dedup, eventos, migrações/restore | R54/R56/R61, migração em cópia e eventos confirmados |
| v0.11 P1 | Índice incremental, ablação, RAG Triad e observabilidade operacional | R55/R59–R60, benchmark independente, não promover se piorar |
| v0.12 P2 | Score, analytics/indicadores, notificações internas | R57–R58, coorte/denominador, sem conversão inferida |
| v1.0 P0 | Gate de produção privada, Compose/PG, carga, recuperação, aprovação e demo isolada | go/no-go humano com evidências; riscos restantes documentados |
| Futuro P3 | ML calibrado com rótulos reais, cross-encoder se ganho, OCR/CLIP, APIs externas ou SaaS | decisão nova, dado e benefício comprováveis |

Infraestrutura, segurança, observabilidade inicial e revisão independente começam desde a primeira entrega; não postergar requisitos que bloqueiam uso real. Reutilizar PR ativo após conferir estado, commits lógicos; não mesclar etapas de segurança incompletas. Nenhuma nova branch por correção. Datas/versões propostas, sem prazo prometido. Piloto privado antes do SaaS; demo sintética não prova operação real.

## 11. Decisões que exigem validação do produto

- Revisão humana de cada versão de card e catálogo/serviços. A autorização de uso de referências e publicação de materiais autorais não aprova automaticamente conteúdo/status. Não promover até revisar.
- Persona proposta: própria operadora de prospecção da NÓRIA (serviços de marketing/sites/automação), operação local e manual. Medir dor: tempo por abordagem, perda de retornos, reuniões e resultados. Validar com Eduarda antes de inferir ICP/dor/custo.
- Confirmar escopo de score e cobertura/pesos, tipos de evento e coorte; são hipóteses para validar, não probabilidades. Não bloqueia testes de contratos/routing. 
- Definir ambiente de piloto/hardware, objetivo de latência, retenção, RPO/RTO e demo antes de exposição real. Sem novo custo/provedor/deploy implícito.

## 12. Primeira entrega de implementação recomendada

Baseline e revisão de governança/segurança/avaliação primeiro: congelar corpus candidato, formalizar adesão EARS após aprovação, CI crítico independente, plano de consulta tipado com um fluxo vertical de fonte autorizada (knowledge + SQL + CRM), teste em modo padrão sem LLM. Não treinar modelo ou aumentar dependências antes de evidência. Produção exige validação independente do processo inteiro (corpus, recuperação, resposta, contrato, infraestrutura, pessoas). Riscos altos: opt-out, isolamento, identidade, aprovação do corpus; médios: erro de roteamento/filtro, regressão de RAG, restore, baixa cobertura comercial. Tratamento por gates, abstenção e revisão humana.

**Não realizado na elaboração:** nenhum treinamento, teste novo, migração, alteração de código ou configuração, envio, deploy, merge, publicação ou aprovação de corpus. Este documento é plano para revisão.

## 13. Refinamento prioritário: diagnóstico de ativos, maturidade e necessidade por serviço (proposta, 27/12/2026)

Necessidade indicada pela Eduarda: o assistente deve identificar **o que a empresa já possui** (mídias/Instagram, landing page, site, automação, sistemas e suporte contábil para declaração de renda), o que precisa ser confirmado e quais serviços são realmente relevantes. Este refinamento entra no slice v0.9b, antes de priorização comercial. Não é aprovação de escopo, preço ou parceria.

### 13.1 Situação do código

- data/catalog.json: PD-01 une site e landing page; CD-01 contém landing de campanha, OI-01 integrações e automação; OI-03 dashboards e sistemas sob medida; CD-02 CRM; OI-02 IA/RAG; PD-02 descoberta local.
- app/crm.py: MK-01 criativos e conteúdo visual, BR-01/BR-02 branding são overlays com status proposed_scope_confirm_before_sale, fora do catálogo principal usado por app/agent.py. MK-01 exclui mídia paga e volume ilimitado. Confirmar gestão/planejamento de conteúdo, produção de criativos e tráfego pago separadamente; não presumir prestação desses serviços.
- app/agent.py escolhe hipótese e subconjunto de serviços pela seção CNAE, com 5 dimensões genéricas (fit, problem, priority, viability, channel) e cobertura mínima de 60%. Detail.tsx permite evidências declaradas. Há evidência web/não pesquisada, branding textual e cadastro manual de canal, mas não inventário estruturado de ativos por empresa nem distinção entre existir e funcionar bem.
- Serviço de contador/declaração de IR não consta no catálogo/CRM/roteamento comercial consultados. Não supor que a NÓRIA é escritório contábil. Confirmar se é profissional próprio habilitado ou encaminhamento autorizado a parceiro e o escopo (IRPF, eventualmente outros serviços separados). Não transformar CNPJ ou pessoa em indicação fiscal automática. O agente não presta orientação fiscal, não calcula tributo, não recebe declarações, CPF, receitas, documentos fiscais ou credenciais; registra somente interesse declarado de encaminhamento comercial. Contato com profissional habilitado depende de revisão, autorização e decisão do usuário. Não ativar serviço até escopo/profissional e condições terem sido confirmados.

### 13.2 Inventário de diagnóstico

| Dimensão | O que registrar/avaliar com evidências | Serviço candidato |
|---|---|---|
| Instagram e mídias digitais | Perfil, presença declarada, bio/oferta/CTA, consistência e formatos de conteúdo, materiais fornecidos, objetivo | MK-01 criativos; planejamento/gestão de conteúdo somente se aprovado, mídia paga somente se aprovado separadamente |
| Landing page | Existência, objetivo/campanha, CTA, formulário, caminho de contato e mensuração declarados | PD-01 ou CD-01; separar site institucional e landing como variantes/entregas aprovadas sem quebrar IDs |
| Site institucional | Existência/URL, conteúdo, navegação, experiência mobile, oferta e contato; declarar itens não examinados | PD-01 e PD-02, construção ou melhorias com escopo |
| Automação | Processo, tarefas repetitivas, ferramentas, integrações, frequência, falhas e tempo informado | OI-01, descobrir requisitos/APIs autorizadas |
| Sistemas | Ferramentas existentes, CRM/ERP, planilhas, dados, processo, limitações e necessidades declaradas | OI-03, CD-02, OI-02 conforme evidência |
| Necessidade de contador | Interesse explicitamente informado em falar com profissional para IR; não avaliar situação fiscal nem pedir dados financeiros ou pessoais | Serviço candidato CT-01, encaminhamento apenas se escopo/parceria aprovado; caso contrário indicar indisponível |

Estado por dimensão: desconhecido (default), não possui (confirmado), possui parcial (escopo identificado), possui (qualidade não inferida), não aplicável; qualidade/adequação distinta, por critério comprovado (não avaliado, adequado ao objetivo, melhoria observada, problema confirmado); origem/tipo de evidência (declaração do operador/cliente, material fornecido, referência/URL cadastrado, observação comprovada), data, ID e vínculo ao workspace/lead, validade/recência, hipótese e pergunta de descoberta. Uma URL/perfil informado não significa conteúdo lido. Ausência de evidência NÃO é ausência do ativo ou oportunidade automática. CNPJ ajuda a contextualizar segmento, nunca prova inexistência de site ou necessidade contábil. Para contabilidade, armazenar apenas o interesse comercial declarado; sem indicar obrigação fiscal/valor.

### 13.3 Decisão e saída

1. Mostrar inventário do que já tem, falta comprovada, qualidade desconhecida e informação a confirmar. Interface em Detail/assistente/branding: campos por dimensão, fonte/data, texto ou evidência manual, perguntas guiadas. Não iniciar busca externa; links são referências até operador verificar/fornecer conteúdo. Análise textual apenas, análise visual real posterior se evidência disponível.
2. Unificar catálogo de serviços aprovado: uma fonte de verdade + escopo/versão/entregáveis/pré-requisitos/exclusões/custo sob orçamento. Preservar IDs e separar variantes de site/landing; migrar overlay MK-01/BR quando aprovados, sem duplicar/cobrança/escopo implícito. Não incluir CT-01 em recomendações de produção sem aprovação expressa; caso informado, permitir revisão/encaminhamento humano autorizado. 
3. Mapear ativo/necessidade observada + objetivo + aderência de serviço + condição de entrega, não somente CNAE. Priorizar melhoria da solução existente quando suficiente; não vender site novo a quem já tem e está satisfeito, nem recomendar todos os serviços. Exibir diagnóstico, lacuna/fato, impacto como hipótese se não medido, prioridade explicável, serviço/variante, fonte da observação, pergunta de qualificação e abordagem pronta para revisão; restrição/opt-out soberanos. O diagnóstico de maturidade é distinto do lead scoring.
4. Dados da dimensão são opcionais e preservam escopo, versão e retenção; sem persistir conteúdo pessoal sensível. Cobertura por dimensão, abster de nota sem evidência. Uso da evidência e cards aprovados deve passar Pydantic e avaliação de adequação, grounding e política; modo determinístico local.

### 13.4 Requisitos candidatos adicionais

| ID | Critério de aceite |
|---|---|
| R64 | Inventário por dimensão com existência, adequação separada, evidência/data/escopo e desconhecido quando não verificado; matriz de fixtures de todos os estados e validação de acesso. |
| R65 | Recomendar apenas serviço/variante aprovado e sustentado pelo objetivo+necessidade, usar CNAE só como hipótese; testes de empresa com ativo adequado, ativo parcial, desconhecido, não possui e necessidade múltipla, sem venda redundante e sem recomendação de escopo não aprovado. |
| R66 | Ao registrar interesse em contador, não inferir obrigação fiscal/solicitar documentos sensíveis; se oferta não aprovada, indicar indisponível/encaminhamento para confirmação humana. Sem emissão, cálculo ou aconselhamento fiscal; opt-out e autorização prevalecem. |

Decisões pendentes da responsável: (1) mídia Instagram é só criativos, inclui calendário/gestão orgânica, ou também tráfego pago? (2) declaração de renda: serviço de contador próprio ou indicação de parceiro habilitado, quais entregáveis? (3) site e landing como ofertas comerciais independentes ou variantes sob PD-01. Não ativar serviços aguardando definição. Código e catálogo ainda inalterados.

## 14. Diagnóstico consultivo adaptativo (refinamento de metodologia, 27/12/2026)

Base conceitual: SPIN Selling, escuta ativa, investigação de problemas/impactos, qualificação e transição consultiva para oferta. Materiais de trabalho privados fornecidos pela responsável foram consultados para extrair padrões metodológicos; não serão copiados, publicados, indexados, nem usados para afirmar preços, números, depoimentos, vagas, garantias, prazos, módulos ou capacidade de outra empresa. Nenhum caso identificável ou dado pessoal desses materiais deve entrar no repositório/dataset. Desenvolver exemplos próprios e sintéticos. Manter R64–R66 do inventário de ativos e a separação entre diagnóstico e lead scoring.

### 14.1 Fluxo de descoberta adaptativa

Diagnóstico estrutural (existência/adequação de ativos e processo) + diagnóstico consultivo (objetivo, situação, problema, impacto real, implicação se continuar, importância/prazo declarado, necessidade/valor da mudança, viabilidade). Aprofundar somente o gargalo que o cliente trouxe, sem formulário de todas as perguntas; gerar uma próxima pergunta clara e neutra conforme informação faltante ou conflitante. Rapport natural e verdadeiro, não solicitar dados íntimos/sonhos para pressionar. Se recusa, parar abordagem; se falta prontidão, subdividir/preparar, oferecer retorno apenas com autorização; respeitar decisão, não transformar objeção em permissão para insistir.

| Estágio | Informação necessária | Saída / prova |
|---|---|---|
| Contexto | negócio, público B2B/B2C, oferta, canais e objetivo declarado | inventário R64 e origem, não pressupor segmento/cliente |
| Situação | como atrai, atende, vende, entrega, fideliza e organiza | mapear ativos, fluxo e capacidade, não exigir dado sensível |
| Problema | gargalo relatado, tentativa anterior e evidência | hipótese até confirmação; um ou mais gargalos, prioridade humana |
| Impacto e implicação | efeitos atuais e futuros informados; período/volume/unidade quando quantificável | consequências evidenciadas ou cenários condicionais, sem perdas financeiras inventadas, medo ou pressão |
| Necessidade e prioridade | mudança desejada, objetivo e prazo real | urgência somente declarada/confirmada, nenhuma falsa escassez |
| Viabilidade | prontidão de oferta, capacidade de atender demanda, preferência autonomia/delegação, orçamento comercial opcional e decisão compartilhada | condições necessárias, objeções declaradas ou desconhecido; não solicitar renda pessoal, limite de crédito, CPF, extratos ou incentivar dívida |
| Síntese e confirmação | descrição do gargalo/efeito/objetivo/restrição e pergunta de validação | operador registra confirmação explícita; se incorreto, revisar sem impor solução |
| Oferta/hand-off | serviço, variante e escopo aprovado aderente ao gargalo priorizado | apresentar diferencial verificável, entregáveis e exclusões, próxima ação e rascunho por canal; orçamento somente catálogo aprovado, revisão e envio manual |

Progresso não exige todos os estágios para uma conversa curta ou mensagem de prospecção. Conta fria sem dados: hipóteses e primeira pergunta leve, não registrar dor confirmada. Estado unknown ≠ no; não repetir pergunta cuja resposta confirmada está atual. Não exigir um "sim" para prosseguir nem usar ancoragem, renda, urgência, prova social não comprovadas; não alegar garantia de venda/ranking/lead. Ofertas específicas somente após evidência suficiente e escopo confirmado; proposta hipotética claramente marcada. Registrar interesse contábil separado (R66) apenas quando declarado; não inferir obrigação fiscal ou coletar documentos fiscais.

### 14.2 Pilares de diagnóstico da NÓRIA (metodologia própria, não pacotes aprovados)

- Presença e posicionamento: clareza, identidade, Google/site/landing, oferta. Se existe ativo, investigar adequação antes de sugerir substituição. PD-01, PD-02, BR-01/02 somente conforme escopo aprovado.
- Conteúdo e relacionamento digital: Instagram, criativos, consistência, objetivo e retorno; MK-01; gestão orgânica/mídia paga só se confirmada separadamente.
- Captação: origem, demanda, público, qualificação, páginas e jornada; CD-01; não confundir pouco volume com baixa conversão.
- Conversão e atendimento: velocidade, objeções, processos de retorno e organização, acompanhamento manual por CRM; CD-02 e OI-01 se elegíveis, sem automação de envio do agente.
- Retenção e recorrência: oferta, satisfação, recompra e acompanhamento autorizado; ações internas de CRM, sem disparo. 
- Eficiência operacional e tecnologia: planilhas/sistemas, gargalos, integração e decisão; OI-01/OI-02/OI-03 segundo evidência/pré-requisito. Contabilidade = dimensão complementar, interesse em encaminhamento profissional aprovado; não usar como pilar universal de venda.

### 14.3 Contrato de descoberta, perguntas e regras de próxima ação

Candidato DiscoverySnapshot: workspace (servidor), dataset_id/record_id ou crm_contact_id autorizado, as_of/version, asset_inventory_refs, objective, confirmed_observations e evidence_ids, candidate_gaps (hipótese), confirmed_gaps, consequences (tipo atual/futuro, declarado/medido/condicional, valor opcional/unidade/período), attempted_actions, priority (declarada/unknown), readiness (unknown/not_ready/ready_for_review), objection_category (unknown, investment, timing, trust, current_solution, shared_decision, autonomy, refusal), next_question, follow_up_permission, confirmation_status, recommended_service_ids (catálogo aprovado), provenance refs e trace_id. Retenção mínima no CRM, sem notas cruas ao provedor, sem dado pessoal sensível, proteger origem/identidade. Canonical facts separados do que ainda não foi validado.

Orquestração: policy check → detectar tipo de necessidade/objeção contextualizada → procurar evidencia/fato conhecido → escolher próxima pergunta em banco autoral por intenção/dimensão/estágio → validar → quando confirmada e elegível, recomendar somente serviço aprovado e rascunho pronto para revisão. Sem LLM obrigatório; regras e templates controlados com RAG comercial para embasamento; LLM opcional, se disponível e autorizado, sujeito a schema e evidência. Operador registra fatos ou simula respostas claramente distinguindo exemplos de clientes reais. Transições determinísticas, testes de contrato; sem avanço automático de stage CRM.

Exemplos de perguntas autorais para fixtures: "Qual etapa da chegada de um novo cliente toma mais tempo hoje?"; "Quando você demora a responder, há registros do que aconteceu com essas solicitações?"; "O que você gostaria de melhorar primeiro, se pudesse escolher apenas um ponto?"; "Você conseguiria absorver mais atendimentos agora ou precisa organizar o processo antes?". Não copiar roteiro de terceiro ou seus detalhes comerciais.

Resposta final: o que já tem → lacuna confirmada (ou hipótese/pendência) → impacto real informado → prioridade/prontidão → serviço/variante aprovado e justificativa → referências da metodologia comercial → mensagem/ação revisável. Se falta confirmação, pedir informação; se recusa, não preparar abordagem/link; se sem capacidade, registrar não pronto e próximo passo consentido, sem pressionar.

### 14.4 EARS candidatos adicionais

| ID | Critério de aceite |
|---|---|
| R67 | Quando cliente informa objetivo/gargalo, fluxo consultivo seleciona pergunta pertinente ao estado conhecido e evita repetir perguntas respondidas; separa hipótese e confirmação. Fixtures para captação, baixa conversão, presença digital, tempo/processos, retenção, prontidão e casos sem informação. |
| R68 | Quando produzir síntese ou proposta, vincula problema, consequência e prioridade à evidência confirmada ou hipótese explícita; não inventa números, preço, escassez, promessa, depoimento ou urgência; sem capacidade ou recusa, não insiste. Testar respostas frias, objeções, compartilhamento de decisão, prontidão/adiamento, ativos existentes, prejuízo não medido e controle de acesso. |
| R69 | Quando selecionar a próxima ação, escolher somente serviço aprovado, observado e proporcional; incluir referência metodológica, mensagem editável e confirmação humana, preservar política R53/R66; teste E2E do fluxo e conjunto independente autoral. |

Prioridade: integrar R67–R69 ao slice v0.9b com R64–R66; governança e proteção permanecem P0. Não publicar material de trabalho privado, preços/casos ou exemplos identificáveis. Oferta contábil e escopo de mídia continuam pendentes de confirmação. Nenhum código, catálogo, dados, PR ou configuração alterados.
