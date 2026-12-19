# ADR-006 — SDR assistido, CSV-first
Data: 2026-12-19 | Estado: aceito para piloto local.

## Contexto
A NÓRIA precisa reduzir o trabalho específico de prospecção e qualificação, com base de empresas real e importação arbitrária. A operadora escolheu busca local e cadastro/importação manual de contatos e evidências comerciais.

## Decisão
Separar perfil SDR de dados cadastrais; armazenar em `sdr_profiles` por dataset e registro, usando o adaptador existente. Campos de CSV são candidatos, não autorização. Salvar perfil com validação Pydantic, origem da observação e da autorização; verificar acesso a cada requisição. O backend não acessa Instagram/WhatsApp, não mantém credenciais nem envia mensagens.

Reutilizar a recuperação e o agente de diagnóstico para selecionar estratégia, fontes conceituais e opções de serviço. O compositor determinístico usa etapa, setor e tema de evidência, mantendo a hipótese como pergunta aberta. Ollama é opcional, atua em projeções seguras, não escreve livremente a mensagem SDR nem recebe contatos/observação bruta. Estratégia e rascunho ficam separados para permitir revisão.

Preparar link oficial após confirmação humana: WhatsApp com texto URL-encoded; Instagram perfil com cópia manual da mensagem. Nenhuma conta conectada nem etapa alterada automaticamente. Opt-out bloqueia o fluxo. Históricos e dados importados ficam no banco local privado.

## Alternativas
API Meta: exigiria integração, conta autorizada e condições de uso específicas; desnecessária para este piloto. Automação de navegador/scraping: fora do escopo, instável e incompatível com a decisão de não fazer buscas externas. Geração LLM totalmente livre: aumenta risco de alegações sem evidência e injeção; adotado rascunho controlado.

## Consequências
Requer confirmação humana da identidade/autorizações e registro de resultados. Não verifica contatos reais/mensagens entregues. Permite usar mais de um dataset sem misturar registros; não implementa enriquecimento web, recepção automática, disparos, agendamento autônomo ou acompanhamento sem supervisão. Aprovação do operador não garante liberação pelo provedor. Limites próprios do aplicativo para segurança e recursos não são limites da Meta.
