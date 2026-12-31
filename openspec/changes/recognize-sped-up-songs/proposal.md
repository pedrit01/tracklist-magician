# Proposal

## Why

La aplicación se usa sobre todo con hardcore, hardstyle y newstyle, también cantado. En esos estilos muchos DJ aceleran los temas y Shazam deja de reconocerlos. En una sesión de newstyle cantado reconoció 3 de 11 fragmentos tal como sonaban, y los 11 al ralentizarlos un 6 % o un 12 %.

## What Changes

- Un fragmento que el motor no reconoce se vuelve a probar un 6 % y un 12 % más lento.
- El análisis recuerda la velocidad que funciona y empieza por ella, para no gastar peticiones.
- Se descartan las respuestas que son la sesión de otro DJ, no una canción.
- Las estimaciones de tiempo cuentan las peticiones de más.

Queda fuera: usar el tracklist de la descripción de la sesión, que será otro cambio, y probar varias velocidades con motores de pago, porque multiplicaría su coste.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `track-recognition`: velocidades de cada fragmento, sesiones de otros DJ y velocidad de la segunda pasada.
- `web-ui`: el tiempo que falta tiene en cuenta las peticiones que está necesitando cada fragmento.

## Impact

- **Código**: `src/core/sampling.py`, `src/core/titles.py`, `src/sources/audio.py`, `src/web/jobs.py`, `src/web/engine_catalog.py` y el panel de progreso.
- **API**: cada análisis añade `requests_per_clip`. `max_requests` de Shazam pasa de dos a cuatro peticiones por fragmento de la pasada principal.
- **Datos**: la base de datos no cambia. Las sesiones ya analizadas se quedan como están hasta volver a analizarlas.
- **Tiempo**: una sesión que Shazam apenas reconozca tarda hasta el doble del máximo anterior.
- **Orden**: este cambio modifica requisitos de `add-dj-set-tracklists`, así que se archiva después de él.
