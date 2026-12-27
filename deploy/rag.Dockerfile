FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 NORIA_EMBEDDING_THREADS=1 NORIA_SEMANTIC_ENABLED=1 NORIA_SEMANTIC_REQUIRED=1
WORKDIR /srv
COPY requirements-rag.txt .
RUN pip install --no-cache-dir -r requirements-rag.txt
COPY app app
COPY scripts/prepare_semantic.py scripts/prepare_semantic.py
# Allowlist: no CNPJ rows, CRM export, private fixture, or data directory wholesale.
COPY data/knowledge.jsonl data/knowledge_vectors.npz data/knowledge_vectors_manifest.json data/noria_references_v1.json data/corpus_approvals.json data/
COPY data/branding/branding_knowledge.jsonl data/branding/branding_references.json data/branding/
COPY data/specialists/knowledge.jsonl data/specialists/references.json data/specialists/
RUN python -m scripts.prepare_semantic --collection all && useradd --create-home noria && chown -R noria:noria instance
USER noria
EXPOSE 8001
CMD ["sh","-c","exec uvicorn app.rag_service:app --host 0.0.0.0 --port ${PORT:-8001} --workers 1 --no-access-log"]
