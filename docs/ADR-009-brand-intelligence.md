# ADR-009 — Brand Intelligence baseada em evidência, com handoff explícito

Data: 2026-12-20. Status: implementado para piloto privado; corpus e rubrica exploratórios.

## Contexto
O chat comercial v0.6 distingue consulta CSV e RAG de vendas. O novo pacote inclui 32 cards de branding, 8 referências bibliográficas, 2 metodológicas, rubrica e 32 fixtures sintéticas. Misturar cards e índice comercial invalidaria hashes, rankings e contratos de saída. A operadora não quer custos/busca externa: aceita fornecer o conteúdo da marca manualmente.

## Decisões
- Coleções allowlisted `sales` e `branding`, BM25/TF-IDF + E5/RRF. Corpus, manifest e índice local separados; a versão anterior continua padrão. PostgreSQL usa corpus_sha existente para separar as coleções. Recuperação contextual usa pergunta, termos transparentes de intenção e materiais declarados. Sem indexar evidências privadas ou goldens.
- Entidades brands, brand_evidence, brand_audits na mesma abstração SQLite/PostgreSQL. Todas as operações por workspace; projeto e evidência com IDs explícitos, origem, data opcional, versões imutáveis; revisão de projeto invalida handoff anterior. Exclusão remove derivados. Limites por marca/workspace. O armazenamento é local/privado, não criptografado pela aplicação.
- Roteador explícito na aba Assistente, endpoint independente. Não substituir diagnóstico comercial. Separar fatos no recorte, declarações, hipóteses, recomendações e proposta. Validação de IDs, excertos e referências antes de persistir. URLs são texto, nunca fetch. Sem inferência generativa de branding na v0.7: preservar previsibilidade e custo frente ao resultado insuficiente do 1.5B.
- Rubrica calculada fora do modelo exclusivamente com rating e justificativa humana, requisitos mínimos de tipos, seleção e confirmação. Global nulo abaixo de 70% de cobertura ou 4 critérios. Sem calibração empírica, não usar como indicador de conversão.
- Revisão explícita de auditoria atual; nova conversa comercial com objetivo e resumo limitado, não os excertos, sem envio automático. CRM vinculado opcional; autorização, opt-out e revisão de canal preservados. BR-01/BR-02 catálogo CRM somente escopos propostos, sem preços; preservar histórico comercial e não presumir vínculo com terceiros.
- Publicação autorizada do código e corpus autoral; retirar URLs internas, não publicar pacote privado completo nem dados de clientes.

## Consequências e trabalho restante
Teste de usuário real/WhatsApp/Ollama no equipamento da operadora não reproduzido. Recuperação de branding ainda inferior a vendas; próximo benchmark independente, aprimorar contextualização e avaliar composição generativa somente com modelo local viável. OCR/visão, anexos binários, exportação brand book e automação de canal fora desta etapa. Piloto e revisão humana continuam necessários.
