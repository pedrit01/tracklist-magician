# Design

## Context

El repositorio está vacío: solo hay reglas de trabajo y OpenSpec. La motivación está en `proposal.md` y los requisitos en `specs/`.

Lo que condiciona el diseño:

- **Todo en Docker**, también tests y builds. En el Mac no se instala nada.
- **fake-music-hunter** (FMH) es un proyecto hermano ya probado, con FastAPI, SQLite, SSE y React. Su lector de listas (`src/tracklists/reader.py`) es el contrato de la exportación.
- **YouTube necesita un motor de JavaScript**: yt-dlp recomienda `yt-dlp-ejs` y Deno. Los dos se instalan con los extras `yt-dlp[default,deno]`.
- **ShazamIO 0.9** usa una API no oficial, admite Python 3.10 o posterior y tiene binarios para arm64 y amd64. Su ventana es de 12 s (con 15 s o más Shazam no encuentra nada), no limita el ritmo, y su documentación avisa de respuestas seguras pero equivocadas.
- **AudD** cobra por petición: 300 gratis y después desde 5 $ por 1.000, según su web en diciembre de 2026.

## Goals / Non-Goals

**Goals:**

- Que el núcleo (muestreo, unión, exportación) se pueda probar sin red, sin audio real y en segundos.
- Que cambiar o añadir un motor no afecte al resto.
- Que un fallo a mitad de un análisis largo no obligue a empezar de cero.
- Reutilizar la forma de FMH, para que mantener los dos proyectos sea fácil.

**Non-Goals:**

- Varios procesos o usuarios a la vez.
- Corregir cambios de velocidad o tono del DJ. Lo hace después el cambio `recognize-sped-up-songs`.
- Aprovechar los tracklists escritos en la descripción de la sesión. Lo hace después `use-published-tracklist`.
- Compartir código con FMH mediante un paquete común.

## Mediciones

Sesiones reales del 31 de diciembre de 2026, con precisión normal (tareas 9.3 y 9.4).

- **SoundCloud**, 59 minutos de hardcore cantado, con 20 canciones publicadas. Solo con Shazam, tardó 42 minutos y contestó 124 peticiones, sin perder ningún fragmento. Reconoció 115 de 118 y las 20 canciones. Dos entradas eran equivocadas, una de ellas dada por segura, y otras seis repetían canciones de la lista con otro título o en otra versión.
- **Mixcloud**, 62 minutos de hardcore antiguo, que Shazam apenas conoce: 2,5 peticiones por fragmento. Tras 64 minutos falló porque Shazam limitaba las peticiones, con 72 de 124 fragmentos. Al continuarlo siguió donde estaba, y el usuario decidió pararlo con 104. De esta prueba salen la espera de 5 minutos del apartado 5 y el cambio `keep-partial-results`.
- **YouTube**, tres sesiones con la biblioteca del usuario y Shazam: están en `recognize-from-library`.
- **fake-music-hunter** 2.5.0 leyó el Excel y el CSV de la sesión de SoundCloud sin ajustar las columnas. Buscó sus 31 entradas en 76 segundos: 5 estaban en la biblioteca y 26 no.

## Decisions

### 1. Un solo contenedor: FastAPI, SQLite y React compilado

Python 3.13, FastAPI y uvicorn con un proceso; React, TypeScript y Vite servidos como archivos estáticos.

*Alternativas:* Postgres, Redis y workers separados aportan concurrencia que un usuario no necesita. Next.js añadiría un segundo servidor.

### 2. Estructura del código

```
src/
├── core/          → sin red, sin FastAPI y sin base de datos
│   ├── sampling.py    → posiciones de los fragmentos y segunda pasada
│   ├── merging.py     → detecciones → canciones y tramos
│   ├── titles.py      → separar versión, normalizar para comparar y buscar
│   ├── models.py      → Match, Detection, TracklistEntry
│   ├── times.py       → escribir los minutos
│   └── exporters.py   → CSV, XLSX y texto
├── engines/       → base.py (interfaz), shazam.py, audd.py, pacing.py
├── sources/       → links.py (validar y normalizar), downloader.py (yt-dlp), audio.py (ffmpeg)
└── web/           → app, settings, security, store, archive, tracklist, jobs, engine_catalog, routes/, schemas, spa
frontend/src/      → api/, hooks/, components/, pages/
tests/             → core/, engines/, sources/, web/
```

`core` no importa nada de los demás paquetes. Un test lo comprueba.

### 3. Validar el enlace antes de llamar a yt-dlp

yt-dlp acepta miles de sitios y cualquier URL directa, así que recibir enlaces sin filtrar permitiría usar el servicio para alcanzar la red local. `links.py` compara el dominio exacto con una lista cerrada, exige `http(s)` sin credenciales ni puertos extraños y construye una URL canónica. Solo esa URL llega a yt-dlp, limitado además a los extractores de las tres plataformas.

Los enlaces cortos de SoundCloud se resuelven paso a paso, comprobando el dominio en cada redirección antes de seguirla.

La identidad de la sesión es `(platform, external_id)`, con el identificador que devuelve yt-dlp y restricción única en la base de datos.

*Alternativa:* bloquear direcciones privadas. Una lista de bloqueo siempre deja huecos.

### 4. Descargar el audio completo y después cortar

yt-dlp se ejecuta como subproceso, con `noplaylist`, sin cookies y con el mejor audio de hasta 192 kbps. Un subproceso se puede terminar al cancelar y un fallo suyo no afecta al servicio. ffmpeg extrae cada fragmento como WAV mono de 16 bits a 44,1 kHz.

El audio va a `/data/tmp/<job_id>/`. Se borra en un `finally`, y el arranque vacía `/data/tmp`. Antes de descargar se comprueba el espacio libre con el tamaño estimado más un margen.

*Alternativa:* pedir solo los trozos necesarios por red. Ahorra disco, pero depende del formato de cada plataforma y multiplica las peticiones.

### 5. Interfaz de los motores

```python
class Engine(Protocol):
    name: str
    is_paid: bool
    async def recognize(self, clip: Path) -> Match | None: ...
```

`None` significa que no se reconoce. Los fallos son excepciones con significado: `EngineRateLimited(retry_after)`, `EngineUnavailable` y `EngineAuthError`. Así la especificación de "distinguir fallo de no reconocido" se cumple por construcción.

- **Shazam**: ShazamIO envía una huella, no el audio. Se deja `max_skew` sin activar, porque también descarta la música con la velocidad cambiada, algo habitual en una sesión.
- **AudD**: usa el punto de acceso estándar, una petición por fragmento. El de audios largos cobra igual por cada 12 s, pero obligaría a un segundo flujo de muestreo, progreso y reintento.

`pacing.py` envuelve cualquier motor: intervalo mínimo entre peticiones (Shazam 20 s y AudD 0,2 s, configurable) y peticiones de una en una. Si el motor pide parar, espera 5, 10, 20, 40, 80 y 160 s con variación aleatoria, o lo que indique `Retry-After`. Tras 7 intentos, unos 5 minutos, el análisis falla y se puede reintentar; también si pide más de 5 minutos de una vez. Un fallo de red se repite solo dos veces, tras 2 y 4 s, para no tardar media hora en descubrir que el motor está caído.

Shazam admite 3 peticiones por minuto y rechaza las demás, sin `Retry-After`. Medido en las sesiones de la tarea 9.3: con 13 s entre peticiones contestó 124 en 41 minutos y rechazó unas 60; con 20 s contestó 83 al mismo ritmo, sin ningún rechazo. A ratos admite menos: durante 8 minutos contestó 5 y rechazó 15. En un rato así falló, tras una hora de trabajo, un análisis que se rendía a los 5 intentos, unos 100 segundos; de ahí los 5 minutos. No se cambia de identidad ni de dirección para esquivarlo. ShazamIO repite por su cuenta hasta 20 veces, también ante un 429, así que se sustituye su cliente HTTP por uno propio que hace un solo intento.

### 6. Guardar cada fragmento respondido

Cada respuesta se guarda en `clips` en cuanto llega, también las que no reconocen nada. Un reintento salta las posiciones ya guardadas del mismo análisis. El tracklist se calcula siempre a partir de `clips`, así que mejorar la unión no exige volver a consultar el motor.

*Alternativa:* una caché por huella del audio. No sirve entre descargas si la plataforma entrega otra codificación.

### 7. Unión de detecciones

Función pura `build_entries(clips, duration)`:

1. Ordena por posición y compara las canciones: son la misma si coincide el identificador del motor, o el título y la versión normalizados con algún artista en común. Shazam escribe la misma canción de formas distintas según el disco.
2. Descarta las detecciones únicas con la misma canción a ambos lados.
3. Agrupa las consecutivas de la misma canción. Un hueco de 90 s o más corta el grupo.
4. Calcula minuto, número de detecciones y confianza.
5. Añade los tramos sin identificar entre el final de un grupo y el comienzo del siguiente, y en los extremos.

La segunda pasada llama primero a esta función, toma los tramos sin identificar y genera los puntos medios que caen dentro de ellos. Después se vuelve a unir todo.

El máximo de peticiones es el de la pasada principal por dos, porque hay como mucho un punto medio por intervalo. Ese es el valor que se compara con `TLM_AUDD_MAX_REQUESTS`.

### 8. Modelo de datos

```
sets      id, platform, external_id, url, title, channel, thumbnail_url, duration_s,
          active_job_id, created_at, search_text          UNIQUE(platform, external_id)
jobs      id, set_id, engine, precision, status, error_code, error_message,
          clips_done, clips_total, created_at, started_at, finished_at
clips     job_id, position_s, result (match | none | error), match_json
                                                          PRIMARY KEY(job_id, position_s)
entries   id, set_id, job_id, kind (track | unidentified), position_s, end_s, artist, title,
          version, confidence, detections, label, isrc, artwork_url, link,
          original_json, edited, confirmed, deleted, search_text
```

- `sets.active_job_id` señala el análisis que se muestra. Un reanálisis lo cambia en la misma transacción que inserta sus entradas; si falla, no se toca nada. Eso resuelve "conservar el tracklist anterior".
- `original_json` guarda lo que dijo el motor, para restaurar. `deleted` permite deshacer.
- La búsqueda usa `search_text` normalizado (sin tildes, signos ni mayúsculas) y un `LIKE` con parámetros por palabra. Con miles de sesiones es suficiente; FTS5 complicaría buscar por partes de palabra.
- Las migraciones son una lista numerada aplicada según `PRAGMA user_version`.

### 9. API

| método y ruta | uso |
| --- | --- |
| `GET /api/health` | estado y versiones |
| `GET /api/engines` | motores disponibles, precio y precisiones |
| `POST /api/preview` | datos de la sesión y si ya existe |
| `POST /api/sets` | crear la sesión y su análisis (202); 200 con la existente si ya está |
| `GET /api/sets` | archivo: `q`, `platform`, `status`, `sort`, `order`, `page` |
| `GET /api/sets/{id}` | sesión, análisis y tracklist |
| `DELETE /api/sets/{id}` | borrar |
| `POST /api/sets/{id}/jobs` | reintentar o reanalizar (`discard_edits` si hay correcciones) |
| `POST /api/jobs/{id}/cancel` | cancelar |
| `GET /api/jobs/{id}/events` | progreso por SSE |
| `POST /api/sets/{id}/entries` | añadir canción |
| `PATCH /api/entries/{id}` | editar, confirmar o identificar |
| `DELETE /api/entries/{id}` | quitar |
| `POST /api/entries/{id}/restore` | restaurar o deshacer |
| `GET /api/sets/{id}/export` | `format=csv\|xlsx\|txt`, `include_doubtful` |

Los errores tienen la forma `{"code": "...", "message": "..."}`, con el mensaje en español. Un enlace o una sesión que no se pueden analizar dan 422; un fallo de la plataforma, que puede arreglarse solo, 502.

Reglas de la corrección que no están en la especificación:

- Editar una canción la deja como segura. Si pasa a ser otra (cambian artista, título o versión, sin contar tildes ni mayúsculas), pierde el sello, el ISRC, la carátula y el enlace, que eran de la grabación que reconoció el motor. Restaurarla los recupera.
- "Restaurar" sobre una canción quitada solo deshace el borrado y conserva sus correcciones.
- Los tramos sin identificar no se quitan ni se confirman: se identifican.

La búsqueda exige que todas las palabras estén en la sesión, o entre la sesión y una misma canción. Así "thunderdome angerfist" encuentra a Angerfist dentro de Thunderdome. Si SSE se corta, la interfaz consulta la sesión cada 2 s.

### 10. Exportación según el lector de FMH

- `Título` y `Versión` van separados: FMH usa la columna de versión si tiene valor y solo si está vacía mira el final del título.
- El XLSX empieza con una fila que solo contiene el título de la sesión, porque FMH toma de ahí el nombre de la lista. FMH corta ese texto en ` / `, así que la barra se exporta como ` - `.
- El CSV no lleva esa fila: FMH usa el nombre del archivo.
- `Enlace` es la sesión original en el minuto de la canción, o al principio si la plataforma no lo permite.
- En XLSX, los textos se escriben con tipo cadena. En CSV, los que empiezan por `=`, `+`, `-` o `@` llevan delante un apóstrofo, que FMH elimina al normalizar.

La separación de versión reproduce la idea de `normalize.py` de FMH, con una diferencia: solo separa el paréntesis si contiene una palabra de versión, como pide `tracklists`. Se copia lo necesario en lugar de depender de otro repositorio. Un test usa el lector real de FMH como referencia (tarea 7.4).

### 11. Interfaz

- React, TanStack Query y React Router. La búsqueda, los filtros y la página del archivo están en la dirección, así que volver atrás no necesita código propio.
- `useLiveSet` sigue el progreso por SSE y, si se corta, consulta la sesión cada 2 s. Un aviso general aparece si `/api/health` falla (se consulta cada 10 s, con 5 s de límite).
- La sesión se dibuja como una tira en la que cada canción ocupa lo que dura. Es un atajo para el ratón: se oculta a los lectores de pantalla porque la lista dice lo mismo.
- El tiempo estimado sale de los 20 s por petición medidos con Shazam. De AudD no se promete ninguno hasta medirlo.
- La tipografía (Archivo) va incluida: la página no pide nada a otros servidores, salvo las miniaturas y carátulas, que vienen de cada plataforma. Una política de contenido (CSP) lo garantiza.
- Las pruebas con navegador usan la aplicación real con un motor simulado (`docker/e2e.sh`).

### 12. Protección en local

No hay login, así que las barreras son: puerto publicado solo en `127.0.0.1`, lista de `Host` permitidos (`TLM_ALLOWED_HOSTS`, por defecto `localhost` y `127.0.0.1`) contra ataques de DNS rebinding, y rechazo de las peticiones que modifican datos si traen un `Origin` distinto. La clave de AudD se guarda como `SecretStr` y un filtro la elimina de los registros.

### 13. Configuración

| variable | por defecto |
| --- | --- |
| `TLM_DATA_DIR` | `/data` |
| `TLM_PORT` | `8001` |
| `TLM_STATIC_DIR` | vacío: solo API. La imagen lo apunta a la interfaz compilada |
| `TLM_ALLOWED_HOSTS` | `localhost,127.0.0.1` |
| `TLM_MAX_DURATION_HOURS` | `6` |
| `TLM_SHAZAM_MIN_INTERVAL` | `20` (segundos) |
| `TLM_AUDD_API_TOKEN` | vacío: AudD desactivado |
| `TLM_AUDD_MIN_INTERVAL` | `0.2` (segundos) |
| `TLM_AUDD_PRICE_PER_1000` | `5` (dólares) |
| `TLM_AUDD_MAX_REQUESTS` | `1000` por análisis |

La imagen fija `TLM_DATA_DIR` y `TLM_STATIC_DIR`. El resto se puede cambiar en un archivo `.env`, que `docker-compose.yml` pasa al contenedor si existe. Antes de arrancar se comprueba que se puede escribir en la carpeta de datos.

### 14. Tests sin red

Los motores y el descargador se inyectan en `create_app(...)`. Los tests usan un motor con guion (una lista de respuestas y errores) y un descargador que genera audio con ffmpeg. Las pruebas contra servicios reales llevan la marca `live`, que no se ejecuta por defecto.

## Risks / Trade-offs

- [Shazam cambia o bloquea su API no oficial] → Motor intercambiable, AudD como alternativa y errores claros que no pierden lo reconocido.
- [yt-dlp deja de funcionar con una plataforma, algo frecuente] → Versión fijada en `requirements.txt`, mensaje que propone actualizar, versión visible en `/api/health` y pasos de actualización en el README.
- [Descargar audio puede ir contra las condiciones de las plataformas] → Uso personal, audio temporal, sin cookies ni acceso a contenido restringido. El README lo explica.
- [Sesiones con la velocidad cambiada, mashups y temas inéditos quedan sin identificar] → Los tramos se muestran y se pueden completar a mano. No se promete ningún porcentaje de acierto.
- [El motor se equivoca con seguridad] → Se descartan detecciones aisladas y una sola detección queda como dudosa.
- [Una sesión larga tarda] → A los 20 s por petición medidos con Shazam, la pasada principal de una sesión de 2 horas dura unos 40 minutos con precisión rápida, 80 con la normal y 160 con la exhaustiva, más la segunda pasada. El análisis va en segundo plano y conserva lo ya reconocido.
- [Corte exacto entre canciones] → El minuto tiene la precisión del intervalo elegido y se puede corregir.

## Migration Plan

No hay versión anterior. Se despliega con `docker compose up -d`. Para volver atrás se usa la imagen anterior y una copia de `data/`: las migraciones no se deshacen, así que el README indicará copiar esa carpeta antes de actualizar.
