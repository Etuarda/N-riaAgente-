# ADR-011 — Memória conversacional incremental e nove pilares

Status: implementado em laboratório, aguardando revisão e validação operacional (27/12/2026).

## Decisão

Preservar CSV, CRM, Branding, Adaptive RAG e os corpora históricos v0.9. Adicionar um
vertical slice local: biblioteca autoral especializada em nove domínios, catálogo
expandido com escopos pendentes explícitos e histórico privado de conversas WhatsApp
TXT/ZIP. O usuário confirma o vínculo com um contato existente. Nenhuma integração
Meta, conta conectada, busca externa, disparo, cobrança, coleta fiscal ou treino automático.

## Dados e vínculo de identidade

- Em `wa_imports` o hash SHA-256 é calculado sobre os bytes do TXT, não o nome ou
  embalagem ZIP; chave única `(owner_id,file_hash)`. Um mesmo TXT não pode ser
  atribuído a outro contato do mesmo workspace. Não se guarda o arquivo original.
- Em `wa_messages`, a identidade é `(owner_id,contact_id,fingerprint,occurrence)`.
  Fingerprint SHA-256 de JSON canonicalizado de minuto UTC, papel confirmado
  (cliente/operador) e texto NFC com whitespace externo aparado. Cada ocorrência
  repetida na mesma exportação mantém contador próprio. A transação bloqueia a linha
  do contato e as constraints tornam importação/replay concorrente idempotentes.
- O formato do WhatsApp não inclui identificadores estáveis por mensagem; minutos
  truncados, edições, mensagens apagadas, mudanças de nome e sobreposições parciais
  de ocorrências idênticas não podem ser reconciliados com exatidão. Repetições
  idênticas em um minuto preservam a maior multiplicidade observada; exportações
  parciais indistinguíveis podem subcontar e edições podem permanecer como registros
  distintos. Ordem entre entradas do mesmo minuto em exportações diferentes é aproximada.
- Não são aceitas trocas silenciosas de participante, papel, formato ou fuso.
  A exportação deve ser individual, com dois autores de texto; grupos com apenas
  dois autores não são detectáveis pelo formato e exigem confirmação do operador.
  Alias alterado requer revisão/reconciliação futura (nesta versão, não mesclar).
  Arquivos diferentes do mesmo relacionamento em contatos distintos não são fundidos.
- Fuso IANA e DMY/MDY explícitos; parser Android/iOS para formatos documentados,
  linhas multiline e mensagens de sistema sem autor. TXT UTF-8 ou ZIP contendo
  exatamente um TXT, até 5 MiB, 300 entradas, razão de expansão <=250, sem extração
  de arquivos, sem abrir mídia, sem caminhos inseguros/criptografados. 40 mil
  mensagens/exportação, 100 mil/contato, texto por mensagem até 12 mil caracteres.
- Excluir histórico apaga mensagens/manifests no banco ativo; síntese e evidências
  são calculadas sob demanda e não indexadas publicamente, então não há vetor privado
  persistente. Recusa persistente e eventos confirmados não são apagados por esta ação.
  Backup, logs de servidor/proxy, cópias manuais e cache/sessões do navegador têm
  políticas de retenção próprias; exclusão física de backups não foi implementada.

## Copiloto e governança

1. CRM > contato > Copiloto WhatsApp: prévia, escolha de autor cliente e consentimento;
   importação, contador novas/duplicadas/únicas, timeline paginada e consulta opcional.
2. Recuperação lexical parametrizada por contato, com 60 mensagens recentes e até
   24 mensagens antigas relevantes ao foco. Regras conservadoras de temas, objeções e
   inventário sugerido a partir de declarações explícitas; conflitos → revisão. Não
   atualiza ativo, etapa, score, proposta ou fatos do CRM sem confirmação.
3. RAG: mantém vendas/branding e adiciona `specialists` com tags de domínio e serviço;
   BM25/TF-IDF/RRF lexical (sem índice E5 novo), seleção por serviço e até dois temas
   adicionais a partir de evidência. IDs de fontes válidos, 25 referências e 37 cards.
   Bibliografia conceitual original; referências sem link verificado marcadas como tal;
   não foram obtidos nem indexados livros integrais. Em laboratório, conteúdo em
   revisão; piloto exige aprovação por hash e IDs, sem promover automaticamente.
4. O texto recebido não é enviado ao modelo local ou externo nem a índice público.
   Composição determinística, fontes e IDs de mensagens separados, edição manual,
   abstenção em recusas, suspeita de instrução embutida ou resposta pendente. Não é
   interpretação semântica perfeita nem chat generativo irrestrito. A busca histórica
   usa correspondência textual, portanto sinônimos e flexões podem não ser recuperados.
5. Reexportações não são novos contatos/novos eventos comerciais. Detecção de recusa
   em mensagens novas do cliente aplica hold na mesma transação; não classificar mensagens
   do operador como recusa; revisão humana de ambiguidades. A heurística tem falsos
   positivos/negativos possíveis. Dados importados não equivalem a autorização de envio.
6. Assistente comercial usa histórico WhatsApp importado quando vinculado ao contato
   e opção ativada; opção de manter RAG geral. Rascunho vinculado à revisão da memória e
   cadastro; backend recusa link desatualizado, valida bloqueio e autorização. Link apenas
   prepara texto; o operador envia e confirma evento manualmente. Um link já aberto pode
   permanecer fora do controle do CRM. Não implementar bot pessoal por automação de UI.
7. Serviços adicionais (branding, criativos/conteúdo, tráfego e contabilidade) são
   propostas com capacidade/escopo a confirmar. Contabilidade somente triagem de interesse
   e encaminhamento a profissional, sem orçamento, documento fiscal, orientação fiscal
   individual ou declaração automatizada. Verba de mídia distinta de gestão; não prometer ROI.

## Interfaces

`GET /api/crm/contacts/{cid}/conversation` (contadores e revision), `POST /preview`,
`POST /import`, `GET /messages?limit=30&offset=0`, `POST /advice`, `POST /open`,
`POST /delete` sob essa raiz. JSON base64 limitado, resposta de validação sanitizada;
sem upload externo. `/api/assistant/chat` aceita `use_conversation` (default true),
`/api/knowledge?collection=specialists` consulta o corpus; `/api/knowledge/status`
inclui a coleção e `/api/catalog` apresenta catálogo ampliado. Migração aditiva schema 10;
DDL do manifesto CSV fica depois de datasets (FK PostgreSQL). No startup de banco legado
não se apagam dados nem se reconstrói corpus. Testes usam dados exclusivamente sintéticos.

## Evolução posterior

- Validar com exportações comerciais autorizadas, formatos de aparelhos e amostra
  independente; ampliar parser e reconciliação explícita de aliases/identidades.
- Melhorar PLN, inferência de SPIN, avaliação de groundedness e memória de longo prazo;
  não prometer aprendizado automático ou propensão de conversão sem rótulos reais.
- Gate corpus + escopos, retenção e proteção de backups, revisão independente, carga,
  PostgreSQL/restore, E2E Chromium e operação real. Integração Meta oficial opcional
  futura com webhook HTTPS conforme documentação, fila idempotente e políticas
  vigentes; não ativada agora.
