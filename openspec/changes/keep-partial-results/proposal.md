# Proposal

## Why

Un análisis que falla o se cancela solo enseña el motivo y un botón para continuar. Lo que ya había reconocido está guardado, pero no se ve en ningún sitio: ni en la sesión ni en el listado. Pasó con una sesión de 62 minutos en la que Shazam limitó las peticiones tras más de una hora de trabajo. Tampoco se ve nada durante el análisis, salvo cuántas canciones van.

## What Changes

- El tracklist se forma sobre la marcha: cada canción aparece en la sesión cuando se reconoce.
- Si el análisis falla, se cancela o se interrumpe, queda el tracklist de lo analizado hasta ese momento. Se puede corregir, copiar, exportar y buscar como cualquier otro, y el análisis se puede continuar.
- Las partes de la sesión que no se han llegado a analizar se distinguen de las que se analizaron sin reconocer nada.
- El listado de sesiones pasa a llamarse "Historial" y enseña el resultado de todas, también de las que no terminaron: canciones, parte analizada y motivo del fallo.

Quedan fuera: continuar solo un análisis que se ha parado, conservar las correcciones al continuarlo y guardar un historial de los intentos de una misma sesión.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `analysis-jobs`: guardar el resultado mientras avanza el análisis, y qué tracklist se conserva.
- `tracklists`: tramos sin analizar.
- `set-archive`: resultado de las sesiones sin terminar.
- `tracklist-export`: exportar un tracklist incompleto.
- `web-ui`: tracklist en directo, resultado de un análisis parado e historial.

## Impact

- **Código**: `src/core/merging.py`, `src/web/jobs.py`, `src/web/store.py`, `src/web/archive.py`, los esquemas de la API y las pantallas de sesión, inicio e historial.
- **API**: cada entrada añade `analyzed`; el análisis de una sesión, `job_id`, `is_complete` y `percent`; y cada sesión del listado, `analyzed_percent` y `error_message`.
- **Datos**: una migración añade `entries.analyzed`.
- **Orden**: modifica requisitos de `add-dj-set-tracklists` y `recognize-from-library`, así que se archiva después de ellos.
