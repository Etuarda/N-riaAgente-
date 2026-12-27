# Validação v0.10 — laboratório, 27/12/2026

Base: v0.9 (commit 23a5d0c). Sem modificação aos datasets CNPJ, corpus comercial (60) ou
branding (32). Nova coleção: 37 cards autorais, 25 referências, nove domínios, 14 pacotes no
catálogo CRM. Nenhum card promovido: 0/129 aprovados. Escopos adicionais pendentes de aprovação.

| Evidência | Resultado local |
|---|---|
| Baseline antes da edição | 66/66 testes API/unitários |
| Regressão + novos testes de conversa | 77/77 testes API/unitários (11 novos métodos de teste sintético) |
| Importação incremental fixture | 4 mensagens iniciais + 3 novas = 7; ZIP renomeado/TXT/replay/parcial não duplica; duas ocorrências idênticas mantidas |
| Concorrência SQLite | Dois imports concorrentes: 7 inserções no total |
| Segurança | Isolamento de workspace, outro contato, configuração inconsistente, ZIP traversal, validação sanitizada, recusa persistente, texto embutido, revisão desatualizada, exclusão e autorização testados |
| Backend e frontend | Ruff, TypeScript, ESLint, Prettier e build local |
| Integridade corpus | 60 sales + 32 branding + 37 specialists, IDs e referências válidos |
| Evals especialistas | 18/18 Hit@5 de domínio global; 18/18 de serviço@2 com rota de serviço informada (não é acurácia da classificação nem avaliação independente) |
| E2E Chromium | Cenário novo adicionado, não executado localmente: /usr/bin/chromium aponta para binário ausente e CDN de Playwright bloqueada |
| PostgreSQL / Compose | Smoke CI ampliado; ambiente local sem servidor PostgreSQL/Docker, execução real ainda pendente |

Não foram usados dados ou conversas reais na validação. Não houve envio, integração de Meta,
publicação de dados privados ou treinamento. A abertura manual foi validada na API, não
por uma conta conectada. Antes de piloto: revisão de corpus/escopos, qualidade humana e
holdout de mensagens autorizadas, E2E executado, infraestrutura PG/restore, carga, threat
model, retenção, consentimento, segurança de backups e verificação de política. Heurísticas
não garantem identificação de todas as recusas; dedup sem ID original tem ambiguidades;
revisão independente não realizada. Ver ADR-011 para limites de parser, memória e geração.
