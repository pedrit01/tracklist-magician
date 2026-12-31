# Imagen de Tracklist Magician: interfaz web y API.
#
#   docker compose up -d --build
#
# Etapa 1: compila la interfaz. El resultado son archivos estáticos, iguales en
# cualquier arquitectura, así que se compila siempre con la del equipo.
FROM --platform=$BUILDPLATFORM node:22-alpine AS frontend

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build


# Etapa 2: la API, que también sirve la interfaz compilada.
FROM python:3.13-slim

LABEL org.opencontainers.image.title="Tracklist Magician" \
      org.opencontainers.image.description="Obtiene el tracklist de una sesión de DJ a partir de su enlace" \
      org.opencontainers.image.source="https://github.com/pedrit01/tracklist-magician"

# ffmpeg corta los fragmentos de audio. Deno, que yt-dlp necesita para YouTube,
# llega con el extra `deno` de requirements.txt.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Olaf busca los fragmentos en la música del usuario
RUN --mount=type=bind,source=docker/install-olaf.sh,target=/install-olaf.sh sh /install-olaf.sh

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY --from=frontend /frontend/dist/ ./static/

# Usuario sin privilegios, dueño solo de los datos
RUN useradd --uid 1000 --create-home app \
    && mkdir /data \
    && chown app:app /data

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TLM_DATA_DIR=/data \
    TLM_STATIC_DIR=/app/static

USER app
EXPOSE 8001
VOLUME /data

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --start-interval=2s --retries=3 \
    CMD ["python", "-m", "src.web.healthcheck"]

CMD ["python", "-m", "src.web"]
