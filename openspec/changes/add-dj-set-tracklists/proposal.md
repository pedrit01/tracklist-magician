# Proposal

## Why

Saber qué canciones suenan en una sesión de DJ obliga a buscarlas una a una o a pagar un servicio como TrackId.net, con colas de horas. Tracklist Magician hará ese trabajo en el propio Mac: se pega un enlace, se obtiene el tracklist y se lleva a fake-music-hunter, que ya sabe localizar esas canciones en la biblioteca y crear la playlist de Traktor.

## What Changes

- Aplicación web nueva, de un solo usuario, que se ejecuta en Docker y solo es accesible desde el propio equipo.
- Envío de sesiones por enlace de YouTube, SoundCloud y Mixcloud. El audio se descarga de forma temporal y se borra al terminar.
- Cola de análisis persistente, con progreso en directo, cancelación y reintento sin repetir lo ya reconocido.
- Reconocimiento por fragmentos con motor intercambiable: Shazam por defecto (gratis, API no oficial) y AudD opcional con clave propia (de pago, con coste estimado y tope de peticiones).
- Tracklist con el minuto, la confianza de cada canción y los tramos sin identificar, que se puede corregir a mano.
- Archivo de sesiones con búsqueda por sesión, canal, artista y canción.
- Exportación a CSV y XLSX compatibles con fake-music-hunter, y a texto.

Queda fuera: reproductor, playlists propias, fichas de canción y artista, subida de archivos, carpetas locales, cuentas, pagos y publicación en internet.

El análisis de la aplicación de referencia y sus límites está en `replica/recon.md`.

## Capabilities

### New Capabilities
- `set-sources`: enlaces admitidos, metadatos de la sesión, duplicados, descarga temporal y sus límites.
- `analysis-jobs`: cola, estados, progreso, cancelación, reintento, reanálisis y recuperación tras un reinicio.
- `track-recognition`: muestreo, motores, límites de peticiones y coste, y unión de detecciones en canciones.
- `tracklists`: contenido del tracklist de una sesión y su corrección manual.
- `set-archive`: listado, búsqueda, filtros y borrado de sesiones.
- `tracklist-export`: formatos de exportación y compatibilidad con fake-music-hunter.
- `web-ui`: pantallas, estados, accesibilidad e idioma de la interfaz.
- `container-runtime`: imagen, despliegue, configuración, persistencia y seguridad del servicio.

### Modified Capabilities

Ninguna: es el primer cambio del proyecto.

## Impact

- **Código**: el repositorio no tiene código; se crean `src/`, `frontend/`, `tests/` y `docker/`.
- **Dependencias**: FastAPI, yt-dlp con su motor de JavaScript, ffmpeg, ShazamIO, openpyxl, React y Vite.
- **Servicios externos**: YouTube, SoundCloud y Mixcloud para descargar; Shazam recibe huellas de audio y AudD, si se elige, fragmentos de audio.
- **Condiciones de uso**: descargar audio puede ir contra las de las plataformas, y Shazam no ofrece esta API oficialmente. Es un riesgo que asume el usuario; por eso el uso es personal, no se guarda el audio y no se esquivan accesos restringidos.
- **fake-music-hunter**: no cambia. Se usa el formato de listas que ya importa.
