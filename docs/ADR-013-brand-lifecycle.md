# ADR-013 — Marca como unidade de contexto e ciclo comercial

Status: proposto/implementado na v0.12.0; homologação CI pendente.

## Decisão

Manter React, FastAPI, PostgreSQL/SQLite, RAG por coleção e a interface anterior. Preservar contato CRM, inventário de descoberta e evidências de branding. Criar vínculos explícitos por registro da base, reaproveitar o contato e oferecer atalhos para criar/reabrir projeto. O vínculo primário permanece um contato por marca nesta versão; não há sincronização autônoma de sistemas externos.

A marca é o agregado privado de gestão. A migração 11 adiciona tabelas com FK para brands e exclusão em cascata: brand_record_links, brand_workspace_events, brand_chat_turns e brand_chat_guards. Eventos de serviço, métrica e plano são tipados, confirmados e append-only (até 3.000 de cada tipo/projeto). A revisão de serviço protege gravações concorrentes por linha da marca; métricas são projeções da última versão por serviço, indicador e mês; planos por item_id. O relacionamento e o estágio global do CRM não são alterados automaticamente. A formação, gestão de redes sociais e landing específica são candidatos diagnósticos; não são preços, contratos ou escopos aprovados. Contabilidade é encaminhamento habilitado, não aconselhamento tributário.

Diagnóstico, necessidade e decisão são separados. Toda recomendação exige situação e justificativa; qualquer oferta/contrato precisa confirmação humana de escopo. O painel global e por serviço calcula situação atual: ganhos/(ganhos+perdas), denominador zero = indefinido. Métricas observadas são registradas manualmente, sem coleta externa; períodos comparáveis exigem conferência humana. Não atribuir causalidade nem confundir alcance com vendas. Materiais mensais são texto editável ou referência informada, sem publicação/attachments binários ou automação de calendário; status de entregue exige evidência. Rascunhos autorais especializados por serviço têm fontes e exigem revisão.

## Contexto

O chat geral usa sessão atual; chat por marca usa perguntas persistentes no banco (até 100) com janela de 12, contato resolvido no servidor, inventário, diagnóstico vinculado, análises aprovadas e estado operacional. Sem LLM obrigatório. A recuperação bibliográfica remota recebe apenas tópicos permitidos; dados privados não são incluídos no corpus. A leitura do WhatsApp reutiliza a importação incremental privada do CRM, com confirmação, sem API Meta, Zapier ou envio automático. Não se salvam excertos/draft da conversa importada no chat persistido; exclusão da conversa limpa o chat associado e invalida geração concorrente. Histórico persistido é marcado como anterior e não pode abrir mensagem; gerar nova resposta antes de enviar. Mudança de contato, vínculo explícito ou exclusão de evidência limpa histórico pertinente. O envio manual respeita as permissões e bloqueios existentes.

## Consequências e limites

- Escalas de piloto (100 marcas/workspace), leitura agregada por projeto e armazenamento de snapshots; evoluir paginação, índices de eventos e métricas temporais conforme medidas.
- Relatórios são determinísticos, não compreensão semântica geral; sem garantia de qualidade comercial, conversão real ou atualização automática de métricas.
- As mesmas fontes autorais aprovadas sustentam perguntas de diagnóstico, não comprovam observações do negócio. Sem conteúdo privado no GitHub ou logs de teste.
- Planos podem ser revisados, métricas corrigidas por nova versão; não há controle de concorrência otimista por item de plano nesta versão (última revisão registrada vence).
- Nenhuma migração destrutiva de campos antigos. Validar backup e restauração em ambiente do cliente antes de dados reais.
