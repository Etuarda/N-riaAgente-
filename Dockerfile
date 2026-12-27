FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN HUSKY=0 npm ci --ignore-scripts
COPY frontend/ ./
RUN npm run build
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 NORIA_PUBLIC=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY scripts scripts
COPY data data
COPY --from=ui /ui/dist frontend/dist
RUN useradd --create-home noria && mkdir -p instance/models instance/branding_index instance/specialists_index && chown -R noria:noria instance
USER noria
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--workers","1"]
