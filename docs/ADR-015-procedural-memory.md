# ADR 015 — Aprendizado por demonstração na NÓRIA

Status: implementado em desenvolvimento; validação integral de CI e infraestrutura pendente.

## Decisão

A experiência de ensinar uma rotina utiliza *learning by demonstration* simbólico,
não treinamento de pesos, mineração de cliques ou agente irrestrito de navegador.
O DOM marca controles React autorizados com `data-task-action`. Somente cliques
reais nesses botões são observados, sem coordenadas, seletores fornecidos por
usuários, campos de formulários, texto digitado, arquivos ou identificadores de CRM.
Ações consecutivas idênticas são consolidadas. Limite de 30 etapas.

O catálogo de ações é explícito e validado novamente na API. A memória procedural
fica no mesmo banco SQLite/PostgreSQL, não no índice vetorial e não no RAG remoto.
A revisão de tarefas usa controle otimista de versão. Cada execução guarda a
revisão, número de etapas verificadas e estado informado pelo cliente; até 50
execuções recentes por tarefa, com 20 visíveis. Excluir rotina exclui o histórico.
O histórico registra a navegação, não prova que um resultado comercial ocorreu.

## Fluxo

1. Em Tarefas aprendidas, clique em Ensinar nova tarefa; use os controles marcados.
2. Navegue no CRM, assistente, registros e áreas de marca. Para ensinar pesquisa,
   digite um termo na base ativa e clique em Aplicar filtro.
3. Pare, nomeie, remova etapas desnecessárias e salve. Edite ou exclua depois.
4. Execute. A sequência chama o registro interno de ações, aguarda um marcador
   visível da área esperada e interrompe com erro após 12 segundos sem marcador.
   O filtro usa parâmetro solicitado a cada execução, e verifica o término de
   uma consulta com os mesmos parâmetros. Nenhum valor de filtro é persistido.
5. Branding, diagnóstico, métricas, planejamento, consulta da base e abertura
   de importações exigem revisão/seleção humana. Podem ser interrompidos.
   Não há confirmação de upload, mensagens, mutações comerciais ou execução
   fora da NÓRIA.
6. Verifique o histórico. Se o navegador for fechado, a execução fica iniciada
   sem conclusão registrada; não retoma em segundo plano.

## API

- GET/POST /api/learned-tasks
- PUT/DELETE /api/learned-tasks/{id}
- GET/POST /api/learned-tasks/{id}/runs
- PUT /api/learned-tasks/{id}/runs/{run_id}

Todas as rotas usam a autenticação existente, e todas as consultas de tarefas e
execuções usam owner_id, obtido do contexto autenticado, nunca do payload. A
migração aditiva usa schema 12. A lista aceita no máximo 100 tarefas por workspace.

## Limites e evolução

- Não é um navegador autônomo: apenas ações semânticas implementadas. Não aprende
  automaticamente novas ações arbitrárias ou fluxos condicionais a partir de
  cliques não reconhecidos.
- A pesquisa atual usa a base ativa; catálogo nacional de CNPJ por cidade
  precisa de conector oficial/espelho com proveniência, carga e testes próprios.
- A próxima fase pode incluir parâmetros tipados, seleção explícita de contexto,
  geração de rascunhos e ações com guardas/confirmadores específicos.
- Não guardar segredos no nome das tarefas. Autenticação/RBAC, backup e outros
  critérios de produção do projeto permanecem aplicáveis.

## Verificação

Testes API isolados com SQLite temporário: autenticação e isolamento, schema
fechado, revisões e execução idempotente, cancelamento e exclusão em cascata.
Teste E2E integrado: demonstração, reload da memória, reprodução com termo novo
e verificação do resultado. E2E precisa de Chromium e dependências completas.
