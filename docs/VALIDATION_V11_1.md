# v0.11.1 — Correção do copiloto em uso real

## Sintomas e causa
- Quatro perguntas distintas retornavam a mesma âncora EST-02; erros de digitação e pedido de tom informal não tinham rota; objetivos e objeção de porte não estavam representados.
- A mensagem era exibida apenas em textarea; o valor podia não aparecer na seleção/cópia do conteúdo da página.
- A importação TXT/ZIP existia no detalhe do CRM, mas não no copiloto. O chat com memória também ignorava o pedido explícito de diagnóstico e revisão de tom.
- Um teste adicional evidenciou que a recusa "não me procure mais" não era reconhecida; ampliada a regra explícita de recusa.

## Correções
- Roteamento controlado, variantes explícitas de grafia, última intenção substantiva, exemplos SPIN por segmento (arquitetura, atendimento em saúde, alimentação, varejo), objetivos, objeção de porte, revisão de tom e esclarecimento. A fonte vem do card efetivamente aplicado; sem inventar evidências.
- Composição local, sem Ollama ou APIs externas; ainda não equivale a um LLM conversacional geral. A cobertura de variantes é finita. Não implica benchmark de precisão ou avaliação com conversas reais.
- Importador reutilizado no próprio chat com seleção/cadastro manual de contato, prévia/identidade/fuso/autorização, mesmo mecanismo de deduplicação, contexto privado por workspace e contato. O rascunho da sessão é invalidado após importação. A mensagem fica visível como texto e pode ser editada/copiada; envio permanece manual.
- Dados reais, credenciais e conversas privadas não foram usados nos testes.

## Verificação
- 89 testes Python locais passaram, incluindo a sequência relatada (quatro saídas distintas, fontes coerentes), revisão da última intenção, esclarecimento de pergunta desconhecida, recusa e aconselhamento com memória privada.
- Ruff e frontend lint/typecheck/build passaram. Novo teste no Chromium embutido e split cobre as quatro mensagens e upload direto. A execução local do browser é bloqueada pela ausência do binário Chromium real e download indisponível; aguardar CI com browser provisionado.
