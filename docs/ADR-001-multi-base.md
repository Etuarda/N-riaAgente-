# ADR-001 — CSV-first e datasets independentes
Data: 19/12/2026. Status: direção de produto aprovada; usuária solicitou CSV próprio e busca.
## Decisão
Substituir dependência rígida do CNPJ por núcleo CSV-first. Cada dataset possui owner_id, id, headers, mapping, origin; registros têm dataset_id, record_id e payload original. CNPJ opcional, referência de Campina Grande separada e pertencente ao workspace local. Mapeamento opcional e confirmado. ID de linha delimitado por dataset.
## Alternativas
CNPJ fixo é rápido mas impede bases de clientes. Inferência automática apenas pode classificar indevidamente colunas; confirmação manual é melhor. SQL livre gerado por modelo tem alta complexidade e risco; preferir operações tipadas: resumo, busca e perfil de coluna.
## Consequências
JSON raw flexível, tipagem e índices dedicados são próximos passos. Tokens de workspace para convidados: onboarding público, RBAC detalhado, reset de senha, retenção, criptografia, auditoria e rate limit distribuído precisam de produção.
