# Runbook — piloto privado (atualizado na v0.8)

## Escopo e pré-requisitos
- Execução local ou servidor privado controlado pela NÓRIA. Nunca publicar dados originais ou CSVs de clientes sem autorização. Docker Compose preparado, não executado no host de desenvolvimento (Docker ausente). PostgreSQL 16.2 + pgvector 0.6.2 testados em instalação temporária real; imagem Compose pode conter outra revisão de patch/extensão. Tags das imagens devem ser fixadas por digest antes de promover.
- Ollama é opcional e desativado por padrão. Se explicitamente habilitado, o modelo qwen2.5:1.5b-instruct teve digest observado 65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b no smoke. A tag é mutável: verifique digest antes de promoção. E5 revision e hashes em app/semantic.py e data/knowledge_vectors_manifest.json.
- E5 e Ollama têm perfis opcionais; o bootstrap padrão executa sem download de modelo e sem transmissão de dados comerciais. Ollama NO_CLOUD=1. Runtime app em rede privada; external search feature flag off. Não inicie Brave sem nova decisão.
- Inicie com 8 GB RAM/4 vCPU e disco livre adequado (recomenda-se 20 GB ou mais para imagens/modelos). Não são mínimos certificados; medir p95/erros/recurso sob carga real.

## Inicialização
1. Instalar Docker e plugin Compose. Copiar .env.example para .env (gitignore).
2. Gerar valores distintos com `python -c "import secrets; print(secrets.token_hex(32))"` e inserir no arquivo. Nunca registrar em Notion, VCS ou logs; permissões 600. Ativar referência somente no workspace local autorizado via NORIA_SEED_REFERENCE=1 antes de iniciar. A opção não apaga base existente.
3. `docker compose config --quiet`; verificar imagens e recursos; `docker compose up -d --build`; `docker compose ps -a`. Os serviços semantic-init, Ollama e ollama-init não fazem parte da inicialização padrão. Execute somente os perfis opcionais que desejar; em caso de falha, examine logs sem expor segredos.
4. Com o serviço privado ativo, verifique GET /api/health e GET /api/readiness com Authorization: Bearer token (sem colar token em histórico/screenshot). Conecte em 127.0.0.1:8000; teste autenticação, CSV sintético, diagnóstico e rascunho RAG sem LLM. `/api/readiness` não exige Ollama desativado e aceita ranking lexical sem embeddings.
5. Sem docker: siga README. Para usar banco existente privado, preparar pgvector com `python -m scripts.prepare_semantic --pg` antes de inicializar a API.

## Persistência e recuperação
Volumes: dbdata, e5_models, branding_index; ollama_models apenas se ativado. Não usar down -v em dados reais. Backup periódico encrypted e acesso restrito, política de retenção por contrato; validar cópia em ambiente separado:
```bash
umask 077
docker compose exec -T db pg_dump -U noria -d noria --format=custom > noria_backup.dump
# Validar conteúdo: pg_restore -l noria_backup.dump (instalação local compatível)
# Restaurar exclusivamente em banco dedicado vazio, nunca sobrescrever o primário:
docker compose exec db createdb -U noria noria_restore_test
docker compose exec -T db pg_restore -U noria -d noria_restore_test --exit-on-error < noria_backup.dump
```
Procedimento documentado, não ensaiado no Compose. Definir RPO/RTO e validar restore antes do piloto real.

## Controles implementados
Token forte exigido em produção; segregação por workspace e dataset nos endpoints, SQL parametrizado, limite de upload em streaming, rate limit por workspace (120/min, memória de um worker), uma geração concorrente, timeouts, CSP na interface, headers, sem preços automáticos, RRF e fallback explicitados. Docs/OpenAPI desativados em produção. Logs não devem receber tokens/linhas brutas. Acesso local via HTTP não é adequado a rede pública.

## Critérios de promoção ainda pendentes
- Teste real de Compose/volumes, restore, rotação de tokens, expiração, carga, p95, monitoramento e política de descarte. Usar proxy HTTPS com limites de corpo e taxa por IP, autenticação robusta (OIDC/SSO/login + RBAC + audit trail), testes de isolamento na camada SQL/RLS, análise de dependências e revisão independente antes de abrir SaaS. O rate limit atual não cobre ataques distribuídos ou múltiplos processos.
- Adequação LGPD e direito de oposição com revisão responsável; não considerar CNPJ aberto como autorização de contato indiscriminado.
- Avaliação de qualidade do LLM: quatro casos sintéticos (incluindo o LangGraph ponta a ponta) verificam schema/IDs, não adequação comercial. Caso revisão retornou DISCOVERY embora ambos valores sejam permitidos: não se declarou adequação semântica. Criar goldens do agente com saídas esperadas e rubrica humana, incluindo recusas/injeções, e só depois escolher modelo maior.
- Busca em CSV é textual, não semântica. Indexação de dados privados por workspace é evolução futura e deve ter política de remoção/segregação.
- Não há deploy público, domínio, credenciais do usuário ou CI remoto configurados.


## Evolução do agente v0.3
Loop model-driven via schema JSON, três ferramentas read-only, máximo cinco decisões, uma inferência concorrente e orçamento de latência. Logs seguros permitem auditoria de tool/status/tempo/contagem/tokens sem prompt nem CSV. As avaliações sintéticas reais confirmam o protocolo, não relevância comercial; use fallback conservador e revisão humana. Para ativar a estratégia experimental de retrieval no playbook, selecione decomposição + reranking na UI; não substitua baseline até validação independente.

## Modelo generativo opcional
O modo padrão usa composição determinística fundamentada nos cards, sem chamadas ao modelo. Para teste explícito com Ollama, configure `NORIA_LLM_ENABLED=1` no ambiente e inicie o perfil `docker compose --profile llm up -d --build`. A aplicação não espera o download generativo; até o modelo ficar disponível, use o modo local. Para desligar, configure `NORIA_LLM_ENABLED=0` e recrie o container app; interrompa os serviços do perfil se estiverem ativos, preservando todos os volumes. O Compose foi inspecionado estruturalmente, não executado neste ambiente.

## v0.9: execução local e gate de promoção

O Compose passou a iniciar localmente por padrão sem LLM e sem download de E5.
O perfil `semantic` é opcional; prepare e valide antes de habilitar recuperação semântica.
Use `NORIA_PUBLIC=1` apenas na promoção privada com token forte e PostgreSQL; isso
força `NORIA_KNOWLEDGE_MODE=pilot`. O arquivo `data/corpus_approvals.json` inicia vazio
deliberadamente: a revisão de conteúdo é uma decisão humana. Registre o hash exato
da coleção, os IDs revisados, a data e a identidade do revisor autorizado, faça revisão
independente e reconstrua a imagem. Alterar o corpus invalida a aprovação anterior.
O gate atual exige a coleção inteira aprovada em rotas legadas e na readiness; o novo
diagnóstico verifica o card selecionado. Não simular aprovação para obter readiness verde.

Migração aditiva por bootstrap (schema 9) cria snapshots, manifests, holds e eventos
confirmados; não destrói tabelas legadas. Faça backup antes de atualizar, valide em cópia,
mantenha o dump protegido. A recuperação de SQLite foi coberta em teste sintético;
Compose e recuperação de PostgreSQL não foram ensaiados neste ambiente.

## v0.11 — alternativa de deploy separado
O CI da v0.10 já verificou Compose descartável e restore PostgreSQL, não
homologação persistente. O manifesto atual tem 129/129 cards autorizados em
lote pela responsável, vinculado a hashes; referências/escopos ainda exigem
conferência individual e avaliação humana. Veja [RELEASE_VALIDATION](RELEASE_VALIDATION.md).
A v0.11 adiciona [deploy separado e controle de dados por tema](DEPLOY.md),
dois bancos isolados e o job split-delivery. O caminho de produção continua
dependendo da verificação do novo CI, capacidade real dos serviços, segurança,
política de dados e validação de conversas autorizadas. Não confundir publicação
de código com aplicação hospedada, nem usar segredos de fixture na hospedagem.
