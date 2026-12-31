# Proposal

## Why

Shazam falla justo en la música a la que se orienta la aplicación: hardcore, hardstyle y newstyle de remember. No conoce muchos temas, a veces responde con otros y tarda más de una hora por sesión. El usuario ya tiene en su disco buena parte de esa música, unos 29.000 archivos. Comparar el audio de la sesión con ellos reconoció 491 de 908 fragmentos de seis sesiones con tracklist publicado, sin ninguna canción equivocada y en un par de minutos por sesión.

## What Changes

- El usuario indica su carpeta de música y la aplicación crea un índice con la huella de cada canción. Lo hace una vez y después solo procesa lo que cambie.
- Cada análisis busca primero en ese índice y pregunta al motor solo por los fragmentos que falten.
- Las canciones encontradas así indican en qué archivo están.
- Una pantalla nueva, "Biblioteca", sirve para crear el índice, seguirlo y actualizarlo.

Quedan fuera: elegir la carpeta desde la interfaz, actualizar el índice sin pedirlo, analizar solo con la biblioteca, exportar la ruta de los archivos, usar la sección «Música» o los comentarios de YouTube y retirar AudD.

## Capabilities

### New Capabilities

- `music-library`: crear, actualizar y consultar el índice de la música del usuario.

### Modified Capabilities

- `track-recognition`: buscar en la biblioteca antes que en el motor, y combinar las dos respuestas.
- `analysis-jobs`: progreso de la búsqueda en la biblioteca y qué se repite al reintentar.
- `container-runtime`: acceso a la música en solo lectura.
- `published-tracklist`: conservar los datos de una canción de la biblioteca al compararla con la lista del autor.
- `web-ui`: pantalla de biblioteca, y canciones que ya tiene el usuario.

## Impact

- **Código**: `src/core/file_names.py`, `src/core/library_runs.py`, `src/library/`, `src/web/library.py` y sus rutas, nuevos; cambian la unión de detecciones, el análisis, la base de datos, la API y la interfaz.
- **Dependencias**: [Olaf](https://github.com/JorenSix/Olaf) 4.3.1 (AGPL-3.0), un programa externo que va dentro de la imagen, con unos 46 MB.
- **API**: rutas nuevas en `/api/library`. Cada canción añade `library_path` y cada análisis, `library_percent`.
- **Datos**: una migración añade la tabla `library_files`, la fecha de la última actualización y `entries.library_path`. El índice ocupa entre 1,5 y 2 GB en `/data/library`.
- **Despliegue**: `docker-compose.yml` monta los discos del equipo en solo lectura. Variables nuevas: `TLM_DISKS_DIR`, `TLM_MUSIC_DIR` y `TLM_MUSIC_EXCLUDE`. Sin ellas, la aplicación funciona como hasta ahora.
- **Orden**: modifica requisitos de `add-dj-set-tracklists`, `recognize-sped-up-songs` y `use-published-tracklist`, así que se archiva después de ellos.
