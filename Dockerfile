# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# Imagen única para los dos servicios: servidor TCP (server.main) y gateway web.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STATS_DB_PATH=/data/stats.db \
    HOST=0.0.0.0 \
    PORT=8000 \
    TCP_PORT=65432

WORKDIR /app
COPY requirements.txt requirements-server.txt ./
RUN pip install --no-cache-dir -r requirements-server.txt

COPY server/ server/
COPY client_web/ client_web/
COPY start_cloud.py .
COPY tools/check_gemini.py tools/

RUN useradd --create-home --uid 10001 parques \
    && mkdir -p /data && chown parques:parques /data
USER parques

EXPOSE 8000 65432
# Por defecto: ambos procesos en un contenedor (TCP en hilo + uvicorn).
# docker-compose.yml los separa en dos servicios.
CMD ["python", "start_cloud.py"]
