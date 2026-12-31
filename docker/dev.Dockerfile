# Imagen de desarrollo: ejecuta los tests y la aplicación sin instalar nada en el Mac.
#
#   docker build -f docker/dev.Dockerfile -t tlm-dev .
#   docker run --rm -v "$PWD":/app tlm-dev pytest
#
# El código se monta en /app: solo hay que reconstruirla al cambiar los requirements o Olaf.
FROM python:3.13-slim

# ffmpeg corta los fragmentos de audio. Deno, que yt-dlp necesita para YouTube,
# llega con el extra `deno` de requirements.txt.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Olaf busca los fragmentos en la música del usuario
RUN --mount=type=bind,source=docker/install-olaf.sh,target=/install-olaf.sh sh /install-olaf.sh

WORKDIR /app

COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

CMD ["pytest"]
