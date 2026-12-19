# ADR-008 — Assistente comercial conversacional, fontes verificáveis e revisão

**Data:** 2026-12-19. **Status:** implementado em v0.6; piloto privado.

## Contexto
O assistente anterior encaminhava perguntas livres para consulta textual de dados, incapaz de responder naturalmente a uma objeção. A intenção é manter CSV, SDR e CRM, e tornar o RAG de vendas uma experiência independente e acionável, com mensagens prontas e referências conceituais dos livros escolhidos pela operadora.

## Decisão
- Separar chat comercial de consulta analítica. Criar POST /api/assistant/chat, contrato Pydantic e componentes React próprios, sem alterar as bases.
- Usar classificação de intenção explícita, card principal por técnica, recuperação no corpus existente e contexto de catálogo, canal e etapa do contato autorizado no workspace. Não compartilhar linhas ou canais armazenados com Ollama.
- Compor opcionalmente via Ollama local com schema JSON e conjunto permitido de IDs. O servidor deriva etapas do card principal e resolve autor, título e URL no manifesto bibliográfico. São materiais autorais inspirados nas obras, não seus textos integrais.
- Recusar saída malformada, técnica ausente, ID não recuperado, repetições, texto duplicado/incompleto, padrões de promessas, preço e placeholders. Manter estratégias e mensagens controladas por intenção como fallback explícito. Validação estrutural/heurística não é prova semântica.
- Contexto curto de sessão (quatro perguntas e último rascunho), sem transcrição persistente. Revisão humana para copiar; reusar POST /crm/contacts/{id}/open para link de canal autorizado. Link real em clique separado evita bloqueio de pop-up por resposta assíncrona. Registrar resultado manualmente.
- Manter privacidade, opt-out e busca externa desativada. Não criar novo CRM, catálogo paralelo, fila, integrações Meta ou serviços pagos.

## Consequências
Chat sem CSV e fonte rastreável, inclusive sem modelo. O fallback é menos flexível do que um LLM completo; modelo pequeno pode não atingir qualidade textual. O usuário ainda deve revisar cada resposta. Conversa reinicia ao recarregar/trocar contato. Ciclo seguinte: avaliar fidelidade a fonte, contextualização e qualidade de mensagens em um golden set comercial amplo, comparar modelos locais compatíveis com hardware e validar em piloto.
