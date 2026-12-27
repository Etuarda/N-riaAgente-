# ADR-012 — Deploy dividido e contrato de temas públicos

Data: 27/12/2026. Estado: implementado para validação em piloto, sem lançamento público.

## Contexto
A v0.10 está consolidada em main com CRM privado, três coleções (129 cards), aprovação
versionada, geração sem LLM, importações TXT/ZIP e envio humano. O patch original
de deploy separado era de uma versão anterior e não foi reaplicado literalmente.
O modo Compose anterior continua suportado. O deploy dividido é opt-in.

## Decisão
- Front React/Vite no Netlify; API FastAPI no Render; RAG separado com E5/ONNX;
  dois bancos e credenciais distintos em Neon, um para CRM e um exclusivamente vetorial.
- Contrato HTTP versionado por coleção, fingerprint de corpus, referências, aprovação,
  versão de modelo/passagem e vocabulário. As três coleções são allowlist; o RAG devolve
  IDs/ranks válidos, sem texto livre. Rejeitar campos desconhecidos, IDs inválidos,
  duplicados, ranks fora de ordem, versão ou coleção divergente.
- Texto original fica no processo da API. Ela projeta a entrada em até cinco
  identificadores fixos de temas (não é anonimização geral, nem garantia de ausência
  de inferência contextual); o RAG aceita **somente** IDs dessa lista, não texto cru.
  A API combina ranking lexical privado local com o ranking público E5/RRF por tema.
  A granularidade da recuperação muda nesse modo; não alegar paridade com benchmark
  híbrido embutido. Medir em holdout antes de homologar.
- Busca sem tema reconhecido fica local. Rede indisponível, timeout, protocolo inválido,
  corpus divergente ou não aprovado: fallback lexical explícito com cooldown de 15 s.
  A API aceita 200 funcional sem LLM quando corpus aprovado, sinaliza mode
  remote_hybrid/remote_lexical/lexical_rag_unavailable separadamente.
- CORS estrito por origem, inclusive PUT/DELETE; CSP do Netlify gerada da URL HTTPS
  de build; token RAG distinto dos tokens do CRM. RAG sem arquivo de empresas ou
  credenciais do CRM, sem conexão a esse banco. Nenhuma integração de canais externa.
- Implantação de referência gratuita via dois web services autenticados HTTPS:
  free web services não recebem tráfego privado (documentação Render). Serviço RAG
  pago privado é evolução futura, não provisionada. Sem contas ou segredos no Git.
- Deploy manual controlado, não ativar auto-deploy de ambientes reais sem gates.

## Consequências
Mais isolamento, menos custo de memória da API e escalabilidade independente; acrescenta
cold start, latência, dependência de rede, custo operacional e risco de disponibilidade.
O contrato minimiza o que trafega mas não autoriza uso de dados reais no host remoto.
Ainda exigidos política de retenção, revisão de acesso, login individual/RBAC, carga,
observabilidade, medição do E5 em infraestrutura escolhida, consentimento e revisão
humana de mensagens. O modo remoto não transforma resposta controlada em geração LLM.

Referências operacionais:
- https://render.com/docs/blueprint-spec
- https://render.com/docs/private-network
- https://docs.netlify.com/build/configure-builds/file-based-configuration/
- https://neon.com/docs/connect/connect-securely
