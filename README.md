# NÓRIA Intelligence — v0.11.0

Inteligência comercial CSV-first: importe sua base, consulte registros e gere diagnósticos com evidência. Campina Grande é uma referência independente. MVP local / candidato a piloto privado, não um SaaS público final.

## Execução local
Requisitos: Python 3.12+, Node 22+ e npm. **Ollama não é necessário.** Por padrão o agente usa RAG local e composição controlada do playbook; sem cobrança por chamadas de API generativa. O dimensionamento depende da base e dos modelos opcionais.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd frontend && npm ci --ignore-scripts && npm run build && cd ..
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Windows: .venv\Scripts\activate; configure variáveis de ambiente no PowerShell. Abra http://127.0.0.1:8000. Swagger local: /docs.
SQLite usa instance/noria.sqlite3; referência é carregada uma vez. Para habilitar embeddings locais, opcionalmente execute `python -m scripts.prepare_semantic --collection all` antes de iniciar. O E5 (~130 MB) é um modelo de recuperação, não de geração; sem ele o ranking lexical continua disponível. Modelos não são incluídos no ZIP. E5 usa revision e hashes fixos; variante ONNX INT8 x86-64 testada em CPU. Em outra arquitetura a compatibilidade deve ser testada. Sem modelos, a busca textual e o diagnóstico determinístico permanecem disponíveis. Sem internet, reutilize os modelos baixados.

## Uso
1. Importe um CSV genérico, confirme prévia e mapeamento opcional de nome, segmento, cidade, CNPJ. As bases ficam separadas.
2. Consulte registros e perfil de coluna com filtros textuais restritos à base escolhida. Sem busca na internet.
3. Selecione registro e objetivo; qualifique com evidência declarada e gere diagnóstico. Se um modelo local for configurado explicitamente, o checkbox autoriza inferência usando objetivo, categoria, catálogo e trechos do corpus, não linhas brutas de CSV.
4. Score somente com cobertura >=60%, nunca probabilidade de conversão. Rascunhos, propostas e mudanças de estágio exigem revisão humana; preço não inventado. Opt-out bloqueia abordagem.
5. Conhecimento: BM25 + TF-IDF + E5 multilíngue por RRF. O agente recupera a consulta real, independentemente da inferência generativa. A estratégia experimental decomposed incorpora Query Analyzer, cláusulas explícitas e reranking transparente; mantenha baseline padrão. Em produção, pgvector; fallback local E5 ou lexical explícito. Busca CSV continua textual e SQL parametrizado.

## SDR local: WhatsApp e Instagram
- Importe qualquer CSV e mapeie as colunas de WhatsApp comercial, Instagram comercial, observação e fonte (todas opcionais); ou preencha-as na seção **SDR local** do registro. A base CNPJ de referência não contém contatos verificados. Dados importados não significam autorização.
- Confirme contato comercial e autorização de cada canal, registre a origem da autorização e salve. A observação só pode ser usada como hipótese; registre sua fonte. Não inclua dados de pacientes.
- Escolha primeiro contato, qualificação, follow-up ou objeção e o canal. Retorno/objeção exigem interação registrada. A estratégia usa materiais próprios e referências do corpus de vendas recuperadas pelo RAG; Ollama local opcional participa da decisão comercial. O rascunho editável é composto por regras de setor, etapa e tema de evidência, sem afirmar problemas não comprovados.
- Revise a mensagem. **Abrir WhatsApp com mensagem** prepara o texto no WhatsApp via link; **Abrir perfil no Instagram** abre o perfil, e você copia a mensagem para a conversa. Nenhum envio ou confirmação de entrega é automático. Se o navegador bloquear o pop-up, o canal abre na aba atual.
- Registre manualmente o resultado no histórico de interações da NÓRIA. Marcar “Não contatar” impede novas abordagens e a abertura dos canais pelo aplicativo. Nenhuma conta é conectada ao servidor; o navegador/WhatsApp/Instagram precisa de internet quando você decide abrir o canal.
- Sem limite artificial de mensagens geradas localmente; não há disparo em massa, contorno de bloqueios, captura automática de conversas ou promessa de ausência de restrições da Meta. Mantenha as bases comerciais importadas e o banco de execução privados.

Detalhes: [ADR-006](docs/ADR-006-local-sdr.md) e [validação v0.4](docs/VALIDATION_V04.md).

## CRM de relacionamento — v0.5
O menu **CRM** funciona independentemente da base ativa, inclusive sem CSV. Empresas CNPJ não entram automaticamente. Cadastre cada contato comercial já realizado, com resumo verificável da interação, ou vincule um registro cujo contato já foi registrado na prospecção. Pelo CRM, é possível acompanhar vários contatos e filtrar por etapa, empresa e nome. WhatsApp e Instagram continuam preenchidos manualmente, inclusive se houver vínculo com CNPJ; autorização não é importada.

1. Adicione contato e empresa, serviço de interesse, necessidade observada e fonte, canal e autorização quando aplicável.
2. Registre interações reais, etapa (contatado, qualificado, reunião, proposta, ganho, perdido, não contatar), eventual objeção e retorno com ação e data. A data do dispositivo é convertida em UTC.
3. Os avisos de ações vencidas aparecem no CRM e são atualizados a cada 30 segundos enquanto a tela está aberta. Não há agendamento em background nem alertas fora do CRM neste release.
4. Prepare um guia por contato/etapa/serviço/objeção: escopo, diferencial a demonstrar, roteiro original recuperado com IDs de referência, contexto declarado e rascunho editável. A geração é controlada por regras + RAG, não um novo loop Ollama. O catálogo CRM inclui proposta de escopo para criativos, além de sites, captação, CRM, automação, IA e sistemas; não fabrica preços, provas ou garantias.
5. Só abra um canal com mensagem revisada e autorização registrada. O WhatsApp abre com texto; no Instagram copie o rascunho. Registre o resultado manualmente. Opt-out/encerramento bloqueiam nova abordagem; opt-out de registro vinculado também bloqueia o CRM.
6. Sem integração externa nesta versão (decisão da usuária). A futura integração de envio a contatos autorizados deverá usar API oficial, requisitos do provedor, opt-out, fila auditável, aprovação de destinatário e conteúdo, entrega/retry idempotente e credenciais fora do código. Nenhuma API ou conta externa foi ativada.

Documentação: [ADR-007](docs/ADR-007-relationship-crm.md), [validação v0.5](docs/VALIDATION_V05.md). Banco de execução privado; CRM por workspace. Mantém separadas as bases de prospecção, sem alterar CSVs ou corpus históricos.

## Assistente comercial conversacional — v0.6

O menu **Assistente** abre o **Chat comercial** mesmo sem base CSV. A aba **Consultar base** mantém a análise textual dos registros. O chat aceita perguntas livres sobre prospecção, qualificação, objeções, negociação, propostas e follow-up, incluindo criativos, sites, automação, CRM e demais serviços do catálogo. Selecione o canal e, opcionalmente, um contato existente no CRM.

- Cada resposta separa orientação, passos fundamentados, mensagem pronta para revisar/editar/copiar e referências clicáveis. O corpus preservado contém 60 cards autorais inspirados nas nove obras indicadas, não os livros integrais; as referências apontam para a bibliografia registrada e não simulam páginas ou trechos.
- A recuperação usa intenção comercial, contexto do serviço, pergunta recente e ranking RAG existente (BM25/TF-IDF e E5 quando disponível). A técnica principal é obrigatória; IDs das fontes vêm do corpus e não do modelo livremente.
- A conversa mantém até quatro perguntas anteriores e o último rascunho editado no frontend em memória; não persiste transcrições. É possível pedir novo texto ou encurtar a mensagem anterior. Ajustes livres mais sofisticados dependem da qualidade do modelo.
- Se o recurso for habilitado pelo administrador, o checkbox opcional usa somente o provedor local configurado, quando disponível. São enviados o texto digitado pelo operador, contexto recente, cards selecionados, catálogo e etapa do CRM, não registros brutos ou identidade/canais armazenados. Não cole dados sensíveis de pacientes ou clientes no chat.
- O contrato JSON, IDs permitidos, guardrails e verificações de texto rejeitam respostas inválidas, duplicadas, incompletas ou com certas promessas não fundamentadas. A saída controlada do playbook é o modo padrão e permanece disponível se o modelo opcional estiver indisponível, ocupado ou rejeitado; o motivo é exibido na interface. Essas verificações não garantem ausência de toda alucinação.
- Com contato CRM autorizado: revise o rascunho, marque a confirmação e clique **Preparar link do WhatsApp**; após a validação, clique **Abrir WhatsApp com mensagem**. Para Instagram, copie o texto e abra o perfil. Opt-out e escopo do workspace continuam validados no backend. Nenhum envio é automático.
- O modo sem LLM permite mensagens estruturadas e revisáveis, mas não possui a flexibilidade de um assistente generativo; teste exemplos reais autorizados antes de usar com clientes. Não há nova integração externa, transmissão de conversas ou alteração dos datasets.

Documentação: [ADR-008](docs/ADR-008-sales-chat.md), [validação v0.6](docs/VALIDATION_V06.md).

## Brand Intelligence — v0.7: diagnóstico de marca com evidências

No menu **Assistente → Branding**, selecione um projeto ou crie uma marca independente da base CSV. Cadastre objetivo e vínculo CRM opcional; cole briefing, bio, texto do site, descrição visual, concorrentes fornecidos, feedback, catálogo ou métricas. Informe a origem e opcionalmente a data de captura. Uma URL sozinha não é material analisável e nunca é aberta pelo agente. Não cole dados sensíveis de clientes/pacientes.

1. Selecione as evidências e escreva a pergunta. Escolha **Auditoria e plano de melhorias** ou **Proposta de direção e posicionamento**.
2. O assistente recupera a coleção exclusiva de branding, combina a pergunta com os materiais selecionados e sinais de intenção, apresenta excertos, observações restritas ao recorte, hipóteses, prioridades P0–P3 e fontes conceituais. Sem evidências, devolve perguntas de coleta, não um diagnóstico inventado.
3. A rubrica exploratória contém oito critérios (0–4). Notas são informadas e justificadas pelo operador, com referências de evidência e confirmação. O servidor verifica requisitos mínimos de tipos distintos, calcula cobertura e resultado; a nota global é nula abaixo de 70% de cobertura, menos de quatro critérios avaliados ou denominador vazio. Ausência nunca vale zero. Exclusões exigem justificativa e confirmação. Não é certificação de marca, taxa de conversão nem métrica empírica.
4. As evidências são versionadas; relatórios ficam no histórico privado. Alterações no projeto ou nas evidências invalidam a aprovação anterior para handoff; exclusão de evidência remove suas revisões descendentes e todos os relatórios da marca, incluindo trechos derivados. A exclusão da marca preserva CRM e CSV.
5. Revise e aprove uma análise atual com evidência; **Levar contexto ao chat comercial** abre novo chat com pergunta editável e contato CRM vinculado, sem colar os excertos. O chat usa o corpus de vendas, não o de branding. Opt-out bloqueia handoff para contato vinculado. Não altera etapas, não envia mensagens. A revisão e autorização do canal continuam obrigatórias.
6. O catálogo CRM inclui propostas de escopo BR-01 (branding/posicionamento) e BR-02 (identidade/direção de arte), sem alterar o catálogo histórico ou prometer preço/resultado. Confirme a oferta e a capacidade reais antes de vender.

Corpus: 32 cards autorais, 8 livros como referências conceituais, 2 registros metodológicos internos sem links privados; fixtures de avaliação fora do índice. Os 60 cards de vendas, 50 goldens, CSVs, índices e hashes comerciais foram preservados. As coleções possuem identificação, SHA do corpus e índices separados; PostgreSQL filtra pelo hash. Somente cards autorais são indexados, não evidências privadas. O material e a rubrica continuam exploratórios; textos dos livros não foram ingeridos.

**Modo de análise atual:** composição estruturada local com RAG, sem LLM generativo de branding, OCR, upload de imagem/PDF, diagnóstico visual real ou scraping. O chat comercial usa o playbook local por padrão; Ollama permanece opcional e desligado (qualidade limitada do 1.5B). Esta decisão evita aumentar os custos e fabricar achados; propostas atuais são textuais e sujeitas à revisão.

Para ativar a recuperação semântica nas duas coleções com o mesmo E5 já adotado:
```bash
python -m scripts.prepare_semantic --collection all
python -m scripts.evaluate_branding
# opcional, PostgreSQL de teste/piloto configurado:
python -m scripts.prepare_semantic --collection all --pg
```
O primeiro comando prepara o índice de branding em `instance/branding_index` (configurável por NORIA_BRANDING_INDEX_DIR), sem alterar o índice comercial validado. Sem modelo/índice, usa BM25/TF-IDF/RRF lexical. Docker Compose prepara o índice de branding em volume próprio. /api/health expõe a versão e a disponibilidade semântica de branding.

Detalhes: [ADR-009](docs/ADR-009-brand-intelligence.md), [validação v0.7](docs/VALIDATION_V07.md) e [benchmark](docs/branding_retrieval_v07.json).

## Piloto privado com Docker Compose
Veja docs/PRODUCTION.md. Copie .env.example para .env e gere dois segredos hexadecimais independentes (32 bytes). Configure NORIA_SEED_REFERENCE=1 se quiser carregar a referência privada no workspace local. Execute:
```bash
docker compose up -d --build
docker compose ps
```
Somente porta 8000 em 127.0.0.1; banco sem porta publicada. A primeira inicialização do Compose prepara E5/pgvector nas duas coleções; nenhum serviço ou modelo Ollama é iniciado ou baixado por padrão. O aplicativo não usa APIs externas. Brave permanece desativado no compose, no ambiente padrão e na interface.

O endpoint /api/health indica processo ativo e recursos disponíveis. /api/readiness exige token e retorna pronto com banco acessível e recuperação lexical (ou híbrida, se disponível), sem exigir Ollama quando desabilitado. Se Ollama for explicitamente habilitado e indisponível, informa degradação e HTTP 503; o playbook ainda funciona. Validação completa do arquivo Compose no Docker real e publicação ainda pendentes.
- NORIA_WORKSPACE_TOKENS_JSON: objeto workspace → token único >=32 caracteres em produção. Sem cadastro público. Usuários convidados começam sem bases; a referência pertence somente a local.
- Integração generativa opcional: `NORIA_LLM_ENABLED=1` e servidor local configurado. No Compose, configure explicitamente `NORIA_LLM_ENABLED=1` no .env e execute `docker compose --profile llm up -d --build`; a aplicação não fica dependente do init do modelo e pode usar o playbook durante o download. NORIA_LLM_BASE_URL aceita exclusivamente HTTP local (localhost/loopback/ollama). Não inserir chaves de API. Modelo default qwen2.5:1.5b-instruct; limite de uma inferência concorrente. A saída é validada por Pydantic e listas de IDs permitidos. O loop orientado pelo modelo seleciona 3 tools read-only em ordem própria, recebe resultados e decide finalizar ou parar. Máximo 5 decisões, lista dinâmica de tools permitidas, prompt versionado, fallback explícito. Logs seguros contêm duração/tokens e contagens, não texto bruto.
- Modo público exige PostgreSQL, token forte, limite por workspace e um worker. A autorização continua indispensável nas consultas.
- Não exponha ao público sem HTTPS, limite no proxy, RBAC, política de retenção, auditoria, monitoramento e testes de carga/segurança.

## Testes
```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m scripts.prepare_semantic
python -m scripts.evaluate_retrieval
# Somente se optar pelo modelo generativo local e ele estiver iniciado:
# NORIA_LLM_ENABLED=1 python -m scripts.evaluate_agent_live
# NORIA_LLM_ENABLED=1 python -m scripts.evaluate_llm
python -m playwright install chromium
PYTHONPATH=. python tests/e2e_browser.py
# Apenas banco de testes vazio, descartável:
python -m scripts.evaluate_postgres --url postgresql://usuario:senha@localhost:5432/noria_test
```
CHROMIUM_EXECUTABLE indica binário alternativo. Testes usam banco temporário ou de teste e fixtures sintéticas claramente identificadas. A avaliação compara 50 consultas já existentes: hit@5 lexical 84%, E5 74%, híbrido 88%; recall médio 52%, 47% e 53%. Decomposição/reranking: Hit@5 88%, recall médio 55%, MRR@5 0,6657, nDCG@5 0,5106; baseline nDCG@5 0,5009. Não mede taxa de conversão ou qualidade geral de geração.

## Estrutura
app API, ingestão, storage, LangGraph e recuperação; frontend React/TS; data dados reais e corpus; docs EARS, ADR, metodologia, validação e produção; scripts reconstrução, avaliação e indexação. companies.csv e companies.parquet, knowledge.jsonl/golden.jsonl permanecem cópias dos dados originais. Consulte seus manifestos. Modelos, bancos de execução, segredos e dependências não são versionados.


## Arquitetura e evolução v0.3
```text
React (App → features/components → services/api)
                  ↓ HTTP / Pydantic
FastAPI (app.main + api_models)
                  ↓ workspace + dataset autorizados
Storage (SQLite local / PostgreSQL)
                  ↓
LangGraph guardrails → recuperação/catálogo/fallback → agent_core
                  ↓
opcional: LLM local → ação JSON → tool read-only → resultado projetado → LLM
                  ↓
finalização/recusa (IDs allowlisted) → revisão humana
```
`app/agent_core/` contém contratos, tool registry, loop e prompts; `app/query_analysis.py` e `app/retrieval.py` contêm análise e ranking; `frontend/src/` foi dividido em features/components/services/types/lib.
`docs/ADR-005-model-driven-loop.md`, `docs/VALIDATION_V03.md` e `docs/requirements_ears.md` documentam escopo, experimentos, critérios e evidência. Fonte dos dados e licenças em `data/`; versões originais intactas.
Qualidade local: `python -m ruff check app tests scripts`, `python -m ruff format --check app tests scripts`, `npm --prefix frontend run lint`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run format:check`.
CI da v0.3 executado com sucesso; resultados desta versão são documentados separadamente. Referência de custo: modelo local não cobra por chamada, mas exige hardware/energia e possível hospedagem; custos comerciais reais ainda não medidos. Piloto privado, sem envio automático e sem publicação de base de clientes.

As versões Python observadas no ambiente de teste estão em `constraints-tested.txt`; opcionalmente use `pip install -c constraints-tested.txt -r requirements.txt` no Python 3.12 compatível. Não é um lockfile universal para toda plataforma.

## v0.8 — estado comercial e proteção de contato

- O chat lê uma projeção do CRM (etapa confirmada, objeção, serviço, revisão e pendência de retorno); não altera a etapa nem registra envio automaticamente.
- Relatos diretos e indiretos de recusa geram bloqueio persistente do contato vinculado. Sinais ambíguos suspendem mensagens até revisão humana explícita; recusas explícitas não podem ser liberadas nesse fluxo.
- Guia, link de canal, lembretes e SDR da origem vinculada respeitam o bloqueio; a conversa anterior deixa de oferecer cópia/envio quando o bloqueio é detectado na sessão.
- A classificação é heurística local, sem promessa de detecção universal. A composição normal continua fundamentada nos cards autorais e referências conceituais.
- Estratégia experimental MMR: `NORIA_CHAT_RETRIEVAL=diverse`; padrão permanece baseline. Compare via `python -m scripts.evaluate_retrieval_experimental`. Avalie a política com `python -m scripts.evaluate_contact_policy`.
- Contratos e limites: [ADR-010](docs/ADR-010-commercial-state-safety.md), [validação v0.8](docs/VALIDATION_V08.md).

## Evolução v0.9 — diagnóstico adaptativo (laboratório)

Acesse **Registros > Analisar** ou **CRM > contato > Diagnóstico consultivo**.
Registre existência de ativos, fonte e data de observação; selecione o gargalo, preencha
objetivo, impacto informado, mudança desejada e prontidão. Salve para receber a próxima
pergunta SPIN. A síntese confirmada habilita recomendação proporcional de escopo registrado;
uma URL informada não demonstra qualidade. Contabilidade e criativos/branding propostos
aguardam definição comercial; não há coleta de dados fiscais nem indicação automática.
O rascunho é editável e copiado manualmente; também aparece em chat comercial vinculado
quando solicitado diagnóstico de um contato com snapshot salvo.

- `POST /api/assistant/adaptive`: consulta tipada de contagem/lista com filtros explícitos,
  orientação comercial/relacionamento e métricas de eventos confirmados.
- `GET /api/datasets/{did}/manifest`: qualidade e hash da importação (legado pode não ter manifesto).
- `GET /api/knowledge/status`: estado e hash de cada corpus. O modo local `lab` usa
  os cards autorais em revisão; `NORIA_KNOWLEDGE_MODE=pilot` exige aprovação por versão,
  sem promoção automática. `NORIA_PUBLIC=1` força piloto.
- CRM: registre envio/recebimento com tipo, canal e horário real. Métricas não contam
  links preparados. O denominador é contato distinto por canal na janela selecionada.
- Compose local inicia sem Ollama nem preparação de E5. Para preparar E5 de forma
  explícita: `docker compose --profile semantic run --rm semantic-init`; configure
  `NORIA_SEMANTIC_ENABLED=1` e recrie app. Não é necessário para executar o modo lexical.

Acompanhe o escopo, resultados e limitações em [VALIDATION_V09](docs/VALIDATION_V09.md).

## v0.10 — copiloto WhatsApp com importação incremental (laboratório)

Em **CRM > contato > Copiloto WhatsApp**, selecione TXT/ZIP da conversa individual exportada
sem mídias (UTF-8, até 5 MiB), confira o fuso e o formato da data, visualize os dois participantes,
confirme qual é o cliente e autorize o armazenamento privado. Reimporte novas exportações no
mesmo contato: o aplicativo reconhece TXT idêntico e adiciona somente ocorrências ainda não vistas.
A tela mostra mensagens novas, duplicadas e únicas, além da timeline paginada. Exportações de
WhatsApp não contêm IDs estáveis; sobreposição de textos idênticos no mesmo minuto, aliases,
edições e grupos com apenas dois autores exigem atenção. Não confundir contagem com histórico
completo garantido. Alterações de identidade/fuso não são mescladas automaticamente.

Selecione resposta, diagnóstico ou follow-up; o copiloto recupera mensagens recentes e trechos
relevantes, sugere temas/objeções/inventário para revisão e prepara uma resposta com referências
comerciais e especializadas. O Assistente usa essa memória por padrão quando vinculado ao contato
WhatsApp, com opção de desativar. A composição é local e controlada, sem LLM e sem envio de texto
importado a modelos. A abertura do WhatsApp exige revisão e autorização, valida revisão atual da
memória e não confirma envio. Nenhum bot conectado à Meta, API paga ou envio automático.

O catálogo CRM agora tem 14 pacotes (quatro novos, sete de tecnologia preexistentes e três de
criativos/branding preexistentes): nove domínios de conhecimento em `data/specialists/`.
Tráfego pago, auditoria de campanhas, planejamento editorial e encaminhamento contábil têm
escopo preliminar a confirmar, sem preços homologados; contabilidade é somente triagem e
encaminhamento. Os 37 cards autorais (25 referências) aguardam revisão e aprovação de versão
para piloto; livros integrais e conversas reais não são incluídos. `python -m scripts.evaluate_specialists`
valida o benchmark sintético inicial; `python -m scripts.validate_corpus` verifica integridade.
Importações, mensagens e inferências permanecem privadas; excluir histórico apaga dados ativos,
mas respeita bloqueios e eventos confirmados. Veja [ADR-011](docs/ADR-011-conversation-memory-specialists.md)
e [validação v0.10](docs/VALIDATION_V10.md).

## Deploy separado (v0.11)
Frontend Netlify, API e RAG Render, PostgreSQL do CRM e banco vetorial Neon
isolados. Veja [guia](docs/DEPLOY.md), [ADR-012](docs/ADR-012-split-deploy.md).
O modo local permanece intacto; o contrato remoto recebe apenas temas predefinidos
e preserva fallback lexical. Não habilitar dados reais antes de homologar.
