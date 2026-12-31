# Design

## Context

La motivación está en `proposal.md`. La imagen ya se construye para las dos arquitecturas, y `docker-compose.yml` la construye en cada equipo. fake-music-hunter tiene un procedimiento para publicar versiones que funciona.

## Goals / Non-Goals

**Goals:**

- Instalar y actualizar sin construir nada.
- Que la imagen publicada salga exactamente del código etiquetado.

**Non-Goals:**

- Automatizar la publicación.

## Decisions

### 1. La versión va fijada en `docker-compose.yml`
Actualizar es `git pull` y `docker compose up -d`: el archivo trae el número nuevo y Compose descarga la imagen que falta.

*Alternativa:* con `latest`, Compose no descargaría nada si el equipo ya tiene una, y no se sabría cuál está en marcha.

### 2. `image` y `build` juntos
Compose descarga primero y, si no puede, construye. Así se puede arrancar aunque el registro no responda o el paquete todavía sea privado. `docker compose up -d --build` sigue sirviendo para probar el código de la carpeta. A cambio, esa imagen local toma el nombre de la publicada; `docker compose pull` recupera la original.

### 3. Se construye desde la etiqueta de GitHub, en el Mac
`docker buildx` recibe la dirección del repositorio con la etiqueta, no la carpeta de trabajo. Los archivos locales, como `.env` o `data/`, no pueden acabar en una imagen pública. Se publica a mano, como en fake-music-hunter, porque la cuenta no tiene minutos de GitHub Actions.

### 4. El mismo formato que fake-music-hunter
Etiquetas `Version-X.Y.Z` en `main`, y la entrada de `CHANGELOG.md` dentro de `RELEASE_NOTES.md`. Una prueba comprueba que el número coincide en todos los archivos que lo llevan.

### 5. Código fuente de Olaf
Es AGPL-3.0: quien distribuye el programa tiene que decir dónde está el código de esa misma versión. Hasta ahora cada usuario lo descargaba al construir la imagen. La dirección va dentro de la imagen, junto a la licencia, y en el README, que es la página del paquete en GHCR.

## Risks / Trade-offs

- [GHCR crea los paquetes como privados] → Hay que hacerlo público a mano la primera vez. Hasta entonces, quien no tenga acceso construye la imagen.
- [Se olvida cambiar el número en un archivo] → Lo detecta la prueba.
- [Se publica una versión con un fallo] → La anterior sigue en GHCR. La base de datos no se puede bajar de versión, y por eso el README pide una copia antes de actualizar.

## Migration Plan

En un equipo que ya la tuviera, basta con `docker compose up -d`: sustituye el contenedor y usa los mismos datos.
