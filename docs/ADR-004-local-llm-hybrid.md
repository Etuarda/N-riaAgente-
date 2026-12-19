# ADR 004 — Ollama local, busca externa desativada e E5 + RRF
Data: 19/12/2026. Decisão da usuária: Ollama e somente busca local por enquanto.
- Qwen2.5 1.5B Instruct via Ollama nativo /api/chat com JSON Schema: leve, multilíngue, sem custo por chamada. Não é validação de qualidade suficiente para venda autônoma. Modelo maior a avaliar conforme hardware.
- E5 multilíngue small, 384 dimensões, ONNX CPU, mean pooling mascarado, normalização L2 e prefixos query/passage. Índice com SHA do corpus e artefato; consulta privada. pgvector exato (apenas 60 cards, sem HNSW prematuro); fallback NPZ.
- RRF: 0,5 BM25 + 0,5 TF-IDF (grupo lexical) e 1 E5, constante k=60; top 20 E5; top 5 diagnóstico. Benchmark fixo de 50: lexical 42, E5 37, híbrido 44 hits; recall médio 52%,47%,53%. Não presumir generalização.
- Usuário mantém controles: sem busca externa, sem envio de dados brutos ao LLM, sem contatos-autônomos, sem probabilidades de conversão. Objetivo escrito é contexto local não confiável. Schema, allowlists e fallback restringem saídas.
- Fontes técnicas: https://docs.ollama.com/api/chat ; https://ollama.com/library/qwen2.5:1.5b-instruct ; https://huggingface.co/intfloat/multilingual-e5-small ; https://github.com/pgvector/pgvector
