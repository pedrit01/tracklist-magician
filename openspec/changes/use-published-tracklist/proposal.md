# Proposal

## Why

Muchos DJ y canales publican el tracklist en la descripción de la sesión. Hoy no se usa, aunque sirve para lo que el motor hace peor: confirmar canciones detectadas una sola vez, corregir un artista equivocado, señalar lo que no encaja y proponer lo que falta. En la prueba real de newstyle cantado, 4 de 9 canciones detectadas no estaban en la lista del autor y faltaban 2 que sí estaban.

## What Changes

- Se guarda la descripción de cada sesión y se busca en ella un tracklist, con minutos o sin ellos.
- Las canciones detectadas que están en la lista pasan a seguras. Si el título coincide pero el artista no, se usa el del autor.
- Las detectadas que no están en la lista se señalan, sin quitarlas.
- Las que faltan se proponen como dudosas, en el minuto del autor o en uno aproximado según el orden.

Queda fuera: los comentarios de la sesión, los tracklists de otras webs, pegar un tracklist a mano y ahorrar peticiones al motor gracias a la lista.

## Capabilities

### New Capabilities

- `published-tracklist`: leer el tracklist de la descripción y combinarlo con lo reconocido.

### Modified Capabilities

- `web-ui`: indicar qué relación tiene cada canción con la lista del autor.

## Impact

- **Código**: `src/core/published.py` y `src/core/combining.py` nuevos; descarga, base de datos, análisis, API y fila de cada canción.
- **API**: cada canción añade `list_status` y cada sesión, `published_count`.
- **Datos**: una migración añade `sets.description` y `entries.list_status`. Las sesiones guardadas antes consultan su descripción al volver a analizarse.
- **Red**: ninguna petición nueva en las sesiones nuevas, porque la descripción ya llega con el título y la duración.
