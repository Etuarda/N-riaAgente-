# ADR-014 — Agente interativo e navegação guiada

**Estado:** proposta em implementação no PR existente da v0.12.0.

## Decisão

Adicionar um agente flutuante global no frontend React, inspirado no padrão de ajuda contextual do projeto Fly. A navegação é uma responsabilidade de interface; não se cria um segundo agente comercial, um modelo generativo ou uma cópia do CRM.

- Registro tipado e limitado de ações: visão geral, registros, CSV, CRM, pipeline, conhecimento, consulta de dados, branding, diagnóstico 360°, métricas, planejamento mensal, conversa WhatsApp e chat comercial.
- Reconhecimento de comandos em português sem custo de API. Perguntas comerciais livres são encaminhadas, como sugestões editáveis, ao copiloto existente para a consulta real ao RAG e suas fontes.
- Comandos de navegação usam estado e propriedades React, não seletores de DOM, execução de texto ou cliques arbitrários. O contexto de marca selecionado é lembrado durante a sessão da interface.
- Ações de registro, importação definitiva, envio de mensagem e exclusão permanecem sob revisão humana e validação da API. A interface não envia mensagens nem altera dados apenas por navegar. O agente é indisponível durante os modais de autenticação, importação e detalhe.
- Não há LLM externo, pesquisa web ou acesso ao WhatsApp em tempo real. A importação TXT/ZIP usa o fluxo existente, com deduplicação e vínculo ao contato.

## Aceitação

1. Abrir o agente e navegar ao CRM por comando textual.
2. Encaminhar importação do WhatsApp ao painel existente; exigir a seleção do contato quando não vinculado.
3. Encaminhar uma dúvida comercial ao copiloto sem substituir uma pergunta não enviada nem chamar a API automaticamente.
4. Abrir a área de métricas ou planejamento da marca selecionada; se não houver marca, exigir seleção explícita.
5. Abrir o importador de CSV sem importar automaticamente.
6. Não há alteração de autenticação, isolamento de workspace, contratos de API ou corpus.

## Validação

TypeScript, ESLint, Prettier nos arquivos alterados e build Vite aprovados localmente. Reconhecimento de intenções validado em 11 asserções Node. O teste E2E de navegador foi ampliado com navegação, importação de WhatsApp, encaminhamento de perguntas e abas de execução de marca. Execução local do E2E indisponível: o launcher Chromium aponta para um binário ausente. Validar no CI antes de incorporar à main; não declarar disponibilidade em produção antes do deploy e smoke test.
