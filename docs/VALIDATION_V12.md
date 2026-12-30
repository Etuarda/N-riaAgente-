# v0.12.0 — validação e homologação

Base: main após merge do PR #9 (5bbbfbb). Uma PR consolida correções pendentes v0.11.2, projeto centrado na marca, diagnóstico e gestão de oportunidades, acompanhamento pós-venda, metas e materiais mensais.

## Resultados locais
- 97/97 testes unitários/API SQLite em banco descartável. Inclui contexto relatado em português, troca de foco, links entre bases/CRM/marcas, isolamento, importação idempotente, exclusão, status e confirmação, métricas por período, correção de métrica, planos, chat persistente, fontes e ausência de envio automático.
- Ruff check e format, ESLint, TypeScript, Prettier e Vite build aprovados.
- Chromium local: tentativa de executar e2e_browser.py com /usr/bin/chromium falhou na inicialização por ausência de /usr/lib/chromium/chromium. Nenhuma aprovação E2E local declarada.
- PostgreSQL real: sem servidor local; script ampliado no CI para verificar concorrência de decisões, métricas, plano, isolamento e migração idempotente em PG16/pgvector.
- Novo cenário Chromium incorporado aos workflows existentes: diagnóstico por serviço, métrica, material; chat de marca em split; preservação dos cenários anteriores. Aguardar quatro jobs do CI antes do merge.
- Dados de teste exclusivamente sintéticos. Sem conversa real, deploy persistente, API oficial WhatsApp, serviços externos, atualização automática de métricas ou avaliação de usuários reais.

## Revisão da implantação
Preservar as bases, fazer backup e atualizar dependências/build. Não apagar o banco. Conferir /api/health (0.12.0), criar/vincular marca pela base ou CRM, conferir diagnóstico, manter chat geral separado, importar exportação autorizada, registrar oportunidade/contrato/resultado, acompanhar metas e materiais mensais. Validar profissional/escopo contábil e formação. Usar modo local para dados privados. Revisar evidências, fontes, opt-out e permissões de canal. Planejamentos gerados são rascunhos, não publicação.

O CI é necessário, não suficiente para produção persistente: continuam pendentes os critérios operacionais, revisão independente, avaliação com conversas comerciais reais autorizadas, privacidade/RBAC, SLO e monitoramento.
