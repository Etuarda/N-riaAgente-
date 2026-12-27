# ADR-010 — Estado comercial e suspensão de contato
Status: proposto para revisão (v0.8).

## Contexto
A avaliação anterior revelou que relatos indiretos de opt-out e paráfrases de injeção escapavam às regras. O chat tinha histórico efêmero; o CRM já persistia eventos confirmados, mas faltava suspensão explícita entre relato e decisão humana.

## Decisão
- Separar sinal local determinístico do LLM: `none`, `review`, `refusal`. Normalizar caixa, acentos, espaços e caracteres de formatação; bloquear antes da inferência. Sinal não equivale a uma probabilidade calibrada.
- Usar nova tabela aditiva `crm_contact_holds` com chave do contato, sinal, tempo e resolução. Manter recusa ativa mesmo se posteriormente houver ambiguidade. Criação e edição com observação aplicam suspensão na mesma transação. Nenhuma etapa comercial é inferida/alterada automaticamente.
- `GET /api/crm/contacts/{id}/state`: projeção de etapa, objeção, serviço, revisão, retorno, bloqueio e último evento (sem nota). `POST .../hold/review` exige `confirmed_false_positive:true`; apenas ambiguidade pode ser liberada. Recusa exige registro humano de Não contatar, não liberação.
- Bloquear guia, abertura do canal, lembretes e SDR da origem vinculada no momento da nova requisição; links já abertos e ações externas continuam fora do controle do aplicativo. Mensagens antigas são ocultadas na sessão ao receber bloqueio. Nenhum disparo.
- Tratar histórico de chat como efêmero; não persistir perguntas, drafts ou dados pessoais na tabela de suspensão. Preservar escopo de acesso e referências conceituais.
- RAG mantém baseline BM25/TF-IDF/RRF e semântica E5 quando disponível. Experimento MMR local usa candidatos multi-query com 0,8 relevância ordinal e 0,2 penalidade por similaridade TF-IDF. Não promove ranking sem evidência. Não adicionar dependências, custos de API, treino ou buscas externas.

## Consequências e riscos
Um falso positivo pode exigir revisão; a regra ainda pode perder paráfrases ou contextos de negação/hipóteses. As fixtures de engenharia não são dados independentes e não estimam acurácia de produção. A projeção não é memória semântica nem event sourcing completo. A revisão de dúvida é auditada pelo timestamp atual; não há histórico imutável de todas as alterações de suspensão. Links gerados anteriormente não são revogáveis. Validar banco PostgreSQL e Ollama real, casos independentes anotados e revisão de segurança antes de piloto. Não publicar dados privados.
