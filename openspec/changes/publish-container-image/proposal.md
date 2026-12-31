# Proposal

## Why

Para usar la aplicación hay que construir la imagen en cada equipo, y no hay versiones: no se puede saber qué ha cambiado ni volver a una anterior. fake-music-hunter ya publica las suyas en GitHub Container Registry (GHCR) y conviene que las dos se instalen igual.

## What Changes

- Cada versión se publica en GHCR para arm64 y amd64, con su número y como `latest`.
- `docker compose up -d` descarga la imagen de esa versión. Si no puede, la construye, como hasta ahora.
- Cada versión tiene su etiqueta en `main`, su entrada en `CHANGELOG.md` y sus notas en `RELEASE_NOTES.md`, que son el texto de la release de GitHub.
- La primera es la 0.0.1. El código decía 0.1.0, un número provisional que nunca se publicó.
- La imagen indica dónde está el código fuente de Olaf, porque publicarla es distribuirlo.

Quedan fuera: publicar desde GitHub Actions y que la aplicación avise de que hay una versión nueva.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `container-runtime`: imagen publicada, número de versión y código fuente de los programas incluidos.

## Impact

- **Despliegue**: `docker-compose.yml` usa la imagen publicada. Los datos siguen en `./data`, sin cambios.
- **Código**: el número de versión y `docker/install-olaf.sh`.
- **Documentación**: README, `CLAUDE.md`, `CHANGELOG.md` y `RELEASE_NOTES.md`.
- **Orden**: modifica un requisito de `recognize-from-library`, así que se archiva después de él.
