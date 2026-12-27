FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 NORIA_PUBLIC=1 NORIA_KNOWLEDGE_MODE=pilot NORIA_SEMANTIC_ENABLED=0 NORIA_LLM_ENABLED=0
WORKDIR /srv
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY app app
COPY data data
RUN useradd --create-home noria && mkdir -p instance && chown -R noria:noria instance
USER noria
EXPOSE 8000
CMD ["sh","-c","exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log"]
