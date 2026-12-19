# ADR-007 — CRM de relacionamento independente
Data: 2026-12-19. Estado: aceito para piloto privado.

## Contexto
A usuária quer administrar vários contatos já realizados, conduzir vendas de uma empresa de marketing/tecnologia e acompanhar objeções, serviços e retornos. Pediu explicitamente prospecção CNPJ manual (inclusive WhatsApp/Instagram), notificação interna nesta versão e, no futuro, comunicação automática apenas com contatos cadastrados e autorizados por integração oficial.

## Decisão
Separar prospecção de relacionamento. Criar `crm_contacts` e `crm_events` por workspace; origem CNPJ opcional apenas para registro que já tenha estágio de contato real; mais de um contato por empresa é permitido. Nome e histórico da primeira interação são declarações do operador; canais e permissão são manuais. Dados não entram no modelo e não deixam a aplicação automaticamente. Usar o banco existente SQLite/PostgreSQL e DDL aditivo, sem reescrever registros ou corpus.

Manter etapa, objeção, serviço de interesse, observação/fonte, perfil de canal, última/ próxima ação. Mudanças de etapa por eventos explícitos; histórico preservado, data UTC com fuso obrigatório, par ação/data, supressão de recusa. Lembretes vencidos consultados no CRM, atualização a cada 30 s; sem job em background. Opt-out do contato e da origem vinculada bloqueiam o guia/abertura; encerramento perdido bloqueia retomada até nova interação registrada. Identidade/consentimento são declarados, não verificados automaticamente. Não há deduplicação global de identidades por canal; mantenha cadastros distintos somente para relações reais, tratando supressão em todas as referências conhecidas.

Guia comercial usa catálogo permitido (overlay de criativos MK-01 em escopo proposto, preserva limites da marca histórica e não inventa preço) + etapa/objeção + tema derivado da evidência. Recuperar cards por BM25/TF-IDF/semântica quando disponível e incluir referências e roteiro, diferenciar escopo de promessa. Compositor determinístico editável, não geração livre por LLM; a decisão Ollama da prospecção permanece.

No momento apenas link de canal oficial após revisão/consentimento, sem disparos externos. Instagram abre perfil; WhatsApp abre texto. A futura entrega oficial exige autorização específica para finalidade e canal, política/template/janela vigente, onboarding da conta oficial, tratamento de opt-out, idempotência/outbox, verificação de entrega e segredos locais/servidor. Não usar automação de navegador nem contornar bloqueios. Nenhuma integração externa configurada.

## Consequências
Histórico e visão cross-dataset, sem misturar workspaces. Alertas somente quando o usuário consulta CRM; não há bot externo, leitura automática de conversa, scheduler autônomo, entrega automática, identificação de canal, deduplicação global ou múltiplos funis personalizáveis. CRM suporta múltiplos contatos com um funil comum. Validar limites, índices e retenção antes de produção pública.
