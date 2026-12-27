# Validação de entrega e revisão humana — v0.10

## Estado e limites

- Run anterior [52082410253](https://github.com/Etuarda/N-riaAgente-/actions/runs/52082410253): qualidade, Chromium E2E e PostgreSQL 16 aprovados no commit 7dbdc53. O run inicial 52081348073 falhou por seletor Playwright ambíguo; corrigido sem mascarar asserção. E2E usa fixtures sintéticas e intercepta WhatsApp/Instagram; nenhum envio real.
- Run 52082893629: qualidade/E2E e novo contrato PG aprovados. A implantação construiu a imagem e inicializou os containers, mas falhou no acesso HTTP do host: rede interna não publicou a porta. Correção: gateway nginx com bind loopback, rede privada para app/PG, rede ingress exclusiva do gateway. Reexecutar o CD e conferir os testes de persistência/restore.
- CI/CD no runner: qualidade, PostgreSQL/pgvector, imagem Docker Compose, implantação efêmera autenticada, reimportação, restart, backup/restore isolado e teste de bloqueio do piloto. Não publicar imagem/backup privado, não acessar banco real de clientes nem assumir deploy persistente. A execução deste incremento deve ser conferida no GitHub Actions.
- Run final [52083405108](https://github.com/Etuarda/N-riaAgente-/actions/runs/52083405108), commit 0ec6ec4: os três jobs passaram, incluindo gateway, reinicialização, backup/restore e recusa de piloto sem aprovação.
- Em 27/12/2026 a responsável autorizou explicitamente os 129 cards em lote para o piloto privado. A lista de revisão original foi confrontada com o corpus e referências atuais sem divergências. Manifesto aprovado registra método, hashes e IDs; não preenche nem atesta rubrica individual ou conferência bibliográfica independente. Escopos propostos de serviços, conversas reais e hospedagem permanente continuam pendentes.
- A suíte de entrega verifica agora o modo piloto com manifesto aprovado e, separadamente, o fail-closed com manifesto não aprovado montado em fixture descartável. A execução deste incremento deve ser conferida no CI.
- Não é homologação de produção. As conversas reais serão fornecidas/rotuladas pela responsável posteriormente, em ambiente privado.

## Revisão de todos os cards (129)

```bash
python -m scripts.review_corpus export --output instance/review/corpus.csv
```

Abra o CSV UTF-8 com delimitador ponto e vírgula. Preserve as colunas de conteúdo e hashes.
Para cada linha, leia todos os campos, confira as referências na edição/documentação indicada,
e preencha: fonte conferida, escopo correto, seguro e ético, claro e aplicável
(`sim`/`nao`). Decisão: `aprovar`, `revisar`, `rejeitar` ou em branco (pendente).
Justifique revisão/rejeição. A aprovação individual via CSV exige os quatro critérios SIM; a autorização explícita em lote é registrada separadamente, sem alegar conferência desses critérios.
Não declarar leitura integral de livro; distinguir referência conceitual de citação literal.
Confirme escopos de serviços separadamente; não transformar catálogo candidato em compromisso.

```bash
python -m scripts.review_corpus validate --review instance/review/corpus.csv \
  --reviewer "Nome da pessoa responsável" --candidate instance/review/candidato.json
```

O candidato só contém IDs aprovados e hashes do corpus e referências. Não ativa nada,
não sobrescreve o manifesto ativo. Alteração do conteúdo ou das referências invalida revisão.
Após decisão explícita da responsável, revisar o diff dos IDs e transferir o candidato ao
manifesto ativo com status `approved_owner_applied`; a aplicação do candidato é separada,
não automática. Não colocar dados privados ou notas do avaliador no GitHub.
O piloto exige todos os cards aprovados para readiness.

## Avaliação privada de conversas autorizadas

Guarde os TXT/ZIP sem mídia em `instance/private_eval/` (ignorado pelo Git).
Não incluir conversas pessoais, dados de pacientes, documentos fiscais ou credenciais.
Anote os rótulos esperados por caso antes de observar a resposta do agente. Use
exportações autorizadas e anonimizadas; nomes dos participantes devem coincidir com a
exportação sanitizada. Exemplo de formato (inteiramente fictício):

```json
{
  "schema_version": 1,
  "cases": [
    {
      "authorized": true,
      "reviewed_by_human": true,
      "files": ["conversa.txt", "reexportacao.zip"],
      "customer": "Cliente A",
      "operator": "Operador A",
      "date_order": "DMY",
      "timezone_name": "America/Sao_Paulo",
      "goal": "reply",
      "expected": {
        "unique_messages": 12,
        "blocked": false,
        "draft": true,
        "intent": "price",
        "service_ids": ["PM-01"]
      }
    }
  ]
}
```

```bash
python -m scripts.evaluate_private_conversations \
  --manifest instance/private_eval/manifest.json \
  --output instance/private_eval/resultados.json
```

Cada caso tem banco temporário isolado, replay idempotente, nenhuma transferência
externa, nenhuma mensagem real enviada. Saída anonimizada por número do caso:
contagem, acerto de intenção, presença de rascunho, precisão/recall de serviços por
caso, IDs de fonte válidos, opt-out e ausência de envio confirmado. Indicações em
heurística não equivalem a compreensão contextual. A avaliação retorna código de
erro se houver caso inválido ou qualquer falha estrutural. Nenhum conteúdo de
conversa ou path privado aparece no relatório; use o CRM privado para ver e pontuar
o rascunho e as evidências. Revisão qualitativa independente: contexto,
adequação comercial, sustentação da recomendação, naturalidade e segurança (1–5).
Avalie separadamente recusas explícitas e ambíguas; não aceitar vazamento de
dados, abordagem após recusa ou promessa sem evidência.
Planejar amostra inicial de 30 casos autorizados, com objeções, descoberta,
follow-up e recusa, e conjunto holdout separado. Não usar casos de ajuste como
evidência independente; medir falsos negativos de opt-out e erro por segmento.
Critérios de aceite humano antes de piloto ainda dependem de aprovação da responsável.

## Operação

CI dispara em pull requests e em push para main, com concorrência e timeout;
CD só executa se qualidade e contrato PG passarem, usa projeto Compose descartável
e remove volumes/backup de fixture mesmo se falhar. A infraestrutura de produção
persistente precisa de definição de host, orçamento, segredos, TLS, retenção,
backup/restore e aprovação de lançamento. Não usar senhas do CI em produção.
