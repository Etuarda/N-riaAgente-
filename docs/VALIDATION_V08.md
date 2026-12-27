# Validação v0.8 — dezembro 2026

Executada em cópia verificada da branch de branding (PR #4). Não há dados reais de clientes nos testes novos. A base CSV/Parquet original e corpus não foram alterados.

## Testes e qualidade
- 54 testes unitários/API, incluindo os 48 anteriores: passaram.
- Ruff lint/format; TypeScript, ESLint, Prettier e build: passaram.
- E2E atualizado com o caso de recusa indireta; execução local bloqueada por Chromium ausente e download indisponível. Pendente na CI remota.
- Política de contato: 34 fixtures sintéticas de desenvolvimento, 14 recusas, 6 ambíguas e 14 negativas corretamente classificadas. Não é um holdout independente, nem mede performance real.
- Injeção: padrões de paráfrase testados; não é red team completo.
- Avaliação do agente ao vivo passa a sair com código 1 quando qualquer caso falhar e gravar em relatório v08 separado. Ollama real não executado nesta sessão.

## Recuperação (50 casos existentes, lexical, sem E5)
| Estratégia | Hit@5 | Recall médio@5 | MRR@5 | nDCG@5 | Tempo total observado |
|---|---:|---:|---:|---:|---:|
| Baseline | 84% (42/50) | 52% | 0,6813 | 0,5062 | 16 ms |
| Decomposed | 84% (42/50) | 53% | 0,6630 | 0,5050 | 63 ms |
| Diverse/MRR | 84% (42/50) | 53% | 0,6630 | 0,5050 | 179 ms |

MMR não trouxe benefício mensurável sobre decomposed neste recorte e custou mais tempo; baseline mantém prioridade. Esses números medem referências recuperadas, não qualidade de mensagem ou conversão. Tempo depende do ambiente. Não se afirma melhoria semântica nem qualidade de produção. PostgreSQL/pgvector, E5 e Ollama reais pendentes de validação neste incremento.

## Reprodução
```sh
python -m unittest discover -s tests -v
python -m scripts.evaluate_contact_policy
python -m scripts.evaluate_retrieval_experimental
ruff check app tests scripts
ruff format --check app tests scripts
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run format:check
npm --prefix frontend run build
PYTHONPATH=. python tests/e2e_browser.py
```

## Correção incremental — execução padrão sem Ollama
- 56 testes unitários/API passaram (54 anteriores + 2 casos de prontidão e execução sem LLM). O teste verifica resposta com rascunho e fontes, nenhuma chamada ao provedor e readiness 200 sem modelo/embeddings. O modo generativo explicitamente ativado conserva readiness 503 se o modelo estiver indisponível.
- Docker Compose: Ollama/ollama-init pertencem ao perfil opcional llm, app não depende dos serviços e NORIA_LLM_ENABLED=0 por padrão. E5 permanece no bootstrap do piloto; a execução SQLite local pode iniciar sem download de modelo. Compose validado estruturalmente, não executado com Docker.
- O modo sem modelo é composição local baseada no playbook, não geração de texto livre equivalente a um LLM. Nenhum novo branch/PR: ajuste no PR #5.
