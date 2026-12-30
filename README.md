# Tracklist Magician

Aplicación web para uso personal que obtiene el tracklist de una sesión de DJ a partir de su enlace de YouTube, SoundCloud o Mixcloud. Está en desarrollo: ya se puede usar desde el navegador, pero falta la imagen definitiva para arrancarla con `docker compose`.

## Arrancar la versión en desarrollo

```bash
docker build -f docker/dev.Dockerfile -t tlm-dev .
docker run --rm -v "$PWD/frontend":/app -v tlm-node-modules:/app/node_modules -w /app node:22-alpine sh -c "npm ci && npm run build"
docker run --rm -p 127.0.0.1:8001:8001 -e TLM_STATIC_DIR=/app/frontend/dist -v "$PWD":/app:ro -v "$PWD/data":/data tlm-dev python -m src.web
```

Después abre http://localhost:8001. Las sesiones se guardan en `data/`.

## Comprobación de las plataformas

Las plataformas cambian sin avisar. Esta prueba consulta una sesión pública de cada una:

```bash
docker run --rm -v "$PWD":/app tlm-dev pytest -m live tests/sources
```

Última vez que pasaron las tres: 30 de diciembre de 2026, con yt-dlp 2026.12.12.

## Compatibilidad con fake-music-hunter

Comprueba con el lector real de fake-music-hunter que entiende los archivos exportados. Necesita su repositorio al lado de este, que se monta en solo lectura:

```bash
docker run --rm -v "$PWD":/app -v tlm-compat:/out tlm-dev \
  python -m tests.compat.check_fake_music_hunter export /out
docker run --rm -v "$PWD/tests/compat":/check:ro -v "$PWD/../fake-music-hunter":/fmh:ro -v tlm-compat:/out \
  -w /fmh tlm-dev python /check/check_fake_music_hunter.py read /out
docker volume rm tlm-compat
```
