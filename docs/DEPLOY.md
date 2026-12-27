# Deploy separado — v0.11 (piloto privado)

## Componentes
| Serviço | Destino | Arquivo |
|---|---|---|
| React/Vite | Netlify | netlify.toml + frontend/scripts/netlify-headers.mjs |
| FastAPI | Render | deploy/api.Dockerfile + render.yaml |
| RAG E5 por coleção | Render | deploy/rag.Dockerfile + render.yaml |
| CRM | Neon PostgreSQL | banco e usuário exclusivos |
| Vetores | Neon PostgreSQL + pgvector | outro banco e usuário, dedicado ao RAG |

No modo dividido, o RAG recebe apenas IDs de temas predefinidos, nunca consultas
livres, linhas CSV ou exportações de conversa. A API combina contexto lexical local
com ranking de temas público. O processamento de CRM acontece no host da API;
**não é o mesmo que manter os dados na máquina da operadora**. Não importar dados
reais sem homologação e política de privacidade.

## Primeiro: laboratório de integração (dados sintéticos)
Verifique o CI split-delivery. Em máquina com Docker e memória disponível, gere tokens
aleatórios distintos e senhas URL-safe; use arquivo .env não versionado. Não reutilize
credenciais da hospedagem. Configure POSTGRES_PASSWORD, RAG_POSTGRES_PASSWORD,
NORIA_API_TOKEN, NORIA_RAG_TOKEN.
```bash
docker compose -f compose.split.yaml up -d --build --wait
# Consulte somente implantação descartável/fixture, nunca produção.
NORIA_CI_DISPOSABLE=1 python -m scripts.check_split_http --expect-pgvector
docker compose -f compose.split.yaml down
```
Frontend de teste em origem http://127.0.0.1:4173 com VITE_API_URL=http://127.0.0.1:8000.
Não remova volumes de ambiente com dados reais. O CI usa seu próprio projeto e volumes;
teardown descarta apenas fixtures. A imagem RAG baixa modelo público pinado por hash
durante o build e cria índices das três coleções; a API não instala ONNX.

## Provisionamento manual, após aprovação do ambiente
1. Crie dois bancos **separados** no Neon (preferencialmente projetos separados,
   mesma região da API/RAG, por exemplo US East). Crie roles exclusivas, conceda
   acesso apenas ao banco correspondente. A role do RAG deve poder criar extensão
   vector, tabela de embeddings e índices (ou provisionar extensão previamente).
   Use as strings diretas do Neon, TLS com channel_binding=require quando disponível;
   preferir sslmode=verify-full com CA confiável. Não usar URL da API no RAG.
2. Escolha nome e domínio do site no Netlify. Na configuração do site, defina
   VITE_API_URL com a URL HTTPS real da API **antes do build**. O valor é público,
   nunca coloque tokens ou credenciais em VITE_*.
3. No Render, importe render.yaml a partir da versão v0.11 já revisada na main.
   Informe DATABASE_URL diferente em cada serviço e NORIA_CORS_ORIGINS na API,
   exatamente o domínio HTTPS do Netlify, sem barra final. O Blueprint gera
   NORIA_RAG_TOKEN e NORIA_API_TOKEN; o token RAG é compartilhado apenas entre serviços.
   Mantenha deploy manual; opção free é piloto, não SLA de produção.
4. Publique primeiro RAG, depois API, e por fim Netlify. Se o hostname atribuído
   mudar, atualize VITE_API_URL no Netlify e faça novo build; o CSP é gerado a partir
   desse valor, não contém curingas. Ajuste CORS ao domínio final.
5. Entre no frontend com token da API, nunca o token RAG. Para isolamento de
   workspaces use tokens exclusivos via NORIA_WORKSPACE_TOKENS_JSON (segredo no
   painel da API); token compartilhado não substitui login individual/RBAC.
6. Valide em piloto com fixtures. Não habilitar dados de clientes, custos adicionais
   ou anúncios/transmissão automática sem decisão específica da responsável.

## Conferência
- /api/health: database=postgresql, rag=remote, version=0.11.0. Liveness, não prontidão.
- /api/readiness com token: knowledge_ready=true; status ready com NORIA_LLM_ENABLED=0.
- rag.connected=true, rag.semantic=true e três coleções inicializadas com pgvector
  no cenário esperado. A inicialização não comprova saúde futura do banco vetorial;
  examine o retrieval_mode em consultas efetivas.
- Em Conhecimento, selecione Vendas, Branding e Nove pilares especializados.
  remote_topic_fused_hybrid_rrf_pgvector_e5 indica rank E5 em pgvector combinado
  com a busca lexical privada da API. local_e5_pg_unavailable indica fallback do RAG;
  _rag_unavailable indica modo lexical na API; _remote_no_topic indica consulta
  sem tema reconhecido; remote_lexical indica RAG ativo mas sem E5.
- O API/RAG rejeita corpus ou referências desatualizados. Publique a mesma revisão
  dos serviços; diferenças de fingerprint devem causar fallback, não referências falsas.
- Sem Ollama, chat funciona com rascunhos controlados e fontes; não é geração
  equivalente a um LLM.
- Consultas de tema podem alterar ranking em relação à recuperação embutida.
  Faça benchmark separado; não transferir notas anteriores de Hit@5 para este modo.

## Limites e próxima homologação
Serviços free não oferecem garantia de latência (cold start, capacidade limitada);
o plano com 512 MB citado na proposta original precisa de teste real de RSS/p95,
não assuma que E5 cabe em memória. Se falhar, a API mantém fallback, mas híbrido
não está homologado. Deploy produtivo exige capacidade medida e, se necessário,
um serviço privado/pago e orçamento autorizado. A opção gratuita usa HTTPS e token
porque o Render free não recebe tráfego pela rede privada. Não habilitar auto-deploy
real antes de backup/restauração, segurança e aprovação de release.
O uso de Neon implica transferência/armazenamento de dados na região escolhida;
definir retenção, acessos, segurança, contratos e requisitos legais antes de dados reais.
Referências: ADR-012, PRODUCTION.md e RELEASE_VALIDATION.md.

## Variáveis de ambiente
| Variável | Serviço | Uso |
|---|---|---|
| DATABASE_URL | API, RAG | Cada serviço recebe a sua própria conexão, não compartilhar |
| NORIA_RAG_URL | API | Origem HTTPS do RAG (HTTP somente loopback/host rag Compose) |
| NORIA_RAG_TOKEN | API e RAG | Segredo distinto de todos os tokens CRM (>=32 caracteres) |
| NORIA_RAG_TIMEOUT | API | 0,2–10s, padrão 5s, cooldown 15s |
| NORIA_CORS_ORIGINS | API | Origens exatas, sem curinga |
| NORIA_API_TOKEN / NORIA_WORKSPACE_TOKENS_JSON | API | Controle do piloto, nunca frontend build |
| VITE_API_URL | Front | Origem HTTPS real em build Netlify |
| NORIA_SEMANTIC_REQUIRED | RAG | 1 na imagem de nuvem, falha se índices incompletos |
