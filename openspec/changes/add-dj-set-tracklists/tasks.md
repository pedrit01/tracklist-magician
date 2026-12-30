# Tasks

Todos los comandos se ejecutan en Docker. `dev` es la imagen de `docker/dev.Dockerfile`, con el repositorio montado en `/app`.

## 1. Base del proyecto

- [x] 1.1 Crear `docker/dev.Dockerfile` (Python 3.13, ffmpeg) y los `requirements*.txt` con versiones fijadas, incluido `yt-dlp[default,deno]`; verificar que la imagen se construye y que `deno --version`, `ffmpeg -version` y `python -c "import shazamio, yt_dlp"` funcionan dentro
- [x] 1.2 Crear la estructura de `src/` y `tests/`, `pytest.ini` con la marca `live` excluida por defecto y un test que comprueba que `src/core` no importa otros paquetes del proyecto; verificar que `pytest` pasa en `dev`
- [x] 1.3 Implementar `web/settings.py` con las variables `TLM_*`; verificar con tests los valores por defecto y que uno no válido nombra su variable
- [x] 1.4 Crear `create_app()` con `/api/health` y el formato común de errores; verificar con un test y con `curl` contra el contenedor
- [x] 1.5 Sustituir "Project status" en `CLAUDE.md` por la descripción, los comandos de Docker (build, ejecución, todos los tests y uno solo) y la arquitectura; verificar que cada comando funciona tal como está escrito

## 2. Núcleo sin red

- [x] 2.1 Implementar `core/titles.py` (normalizar y separar la versión); verificar con tests los escenarios de versión de `tracklists` y los de tildes de `set-archive`
- [x] 2.2 Implementar `core/sampling.py` (pasada principal, último fragmento, segunda pasada y máximo de peticiones); verificar con tests los escenarios de muestreo, segunda pasada y estimación de `track-recognition`
- [x] 2.3 Implementar `core/merging.py`; verificar con un test por escenario de unión, detecciones aisladas, confianza y tramos sin identificar
- [x] 2.4 Comprobar con datos generados que las entradas salen ordenadas, no se solapan y no superan la duración; verificar que el test pasa con al menos 500 secuencias aleatorias de semilla fija

## 3. Sesiones y descarga

- [x] 3.1 Implementar `sources/links.py`; verificar con tests todos los enlaces de `set-sources`, incluidos dominios que imitan, credenciales en la URL, direcciones IP y redirecciones hacia fuera, sin hacer peticiones reales
- [x] 3.2 Implementar en `sources/downloader.py` la consulta de metadatos y la traducción de errores (privada, directo, región, edad, extractor desactualizado) a mensajes propios; verificar con salidas de yt-dlp grabadas
- [x] 3.3 Implementar la descarga con progreso, cancelación, comprobación de espacio y de duración; verificar con un ejecutable falso que cancelar termina el proceso y que un avance de 30 s se rechaza
- [x] 3.4 Implementar `sources/audio.py` para cortar fragmentos con ffmpeg; verificar la duración y el formato con audio generado en el test
- [x] 3.5 Añadir una prueba `live` por plataforma que consulte una sesión pública; verificar que las tres pasan a mano y anotar la fecha en el README

## 4. Motores

- [ ] 4.1 Definir `engines/base.py` (interfaz, `Match` y excepciones) y el motor con guion para los tests; verificar con un test de contrato que comparten todos los motores
- [ ] 4.2 Implementar `engines/pacing.py`; verificar con un reloj falso el intervalo mínimo, la espera creciente, `Retry-After` y el límite de 5 intentos
- [ ] 4.3 Implementar `engines/shazam.py`; verificar con respuestas grabadas los casos reconocido, no reconocido, exceso de peticiones y caída, y con una prueba `live`
- [ ] 4.4 Implementar `engines/audd.py`; verificar con respuestas grabadas los mismos casos más la clave no válida, y que la clave no aparece en excepciones ni registros

## 5. Datos y análisis

- [ ] 5.1 Implementar `web/store.py` con el esquema y las migraciones numeradas; verificar que una base vacía y una de la versión anterior llegan al mismo esquema
- [ ] 5.2 Implementar el proceso completo de un análisis en `web/jobs.py` (descargar, cortar, reconocer, segunda pasada, unir y guardar cada fragmento); verificar de principio a fin con motor y descargador falsos
- [ ] 5.3 Implementar la cola, la cancelación y la limpieza del audio; verificar los escenarios de cola y cancelación, y que `/data/tmp` queda vacío al terminar, fallar y cancelar
- [ ] 5.4 Implementar reintento y reanálisis; verificar que solo se piden los fragmentos que faltan, que un reanálisis fallido conserva el tracklist y que las correcciones exigen confirmación
- [ ] 5.5 Implementar la recuperación al arrancar; verificar con una base que tiene un análisis en curso y dos en cola
- [ ] 5.6 Implementar el umbral del 10 % de errores y el fallo inmediato por clave no válida; verificar los escenarios de fallo de `track-recognition`

## 6. API

- [ ] 6.1 Implementar `engines`, `preview` y la creación de sesiones con detección de duplicados, estimación y tope de coste; verificar con tests los códigos 200, 202 y 422
- [ ] 6.2 Implementar la consulta, el borrado y el listado con búsqueda, filtros, orden y paginación; verificar todos los escenarios de `set-archive`, incluidos los caracteres especiales
- [ ] 6.3 Implementar la edición de entradas (editar, confirmar, añadir, identificar, quitar y restaurar); verificar todos los escenarios de corrección de `tracklists`, incluido el 409
- [ ] 6.4 Implementar el progreso por SSE; verificar que un cliente que se conecta tarde recibe el estado actual y que el flujo se cierra al terminar
- [ ] 6.5 Añadir la comprobación de `Host` y `Origin`; verificar que las peticiones ajenas reciben 403 y las propias funcionan

## 7. Exportación

- [ ] 7.1 Implementar CSV y XLSX en `core/exporters.py`; verificar columnas, separador, BOM, fórmulas como texto y exclusión de dudosas
- [ ] 7.2 Implementar el texto y los nombres de archivo; verificar los formatos de minuto y los títulos con caracteres no válidos
- [ ] 7.3 Implementar la ruta de exportación; verificar las cabeceras de descarga y los casos 409
- [ ] 7.4 Comprobar la compatibilidad con FMH ejecutando su lector sobre archivos exportados, con su repositorio montado en solo lectura en un contenedor; verificar que detecta artista, título y versión, el número de canciones y el nombre de la lista, y documentar el comando

## 8. Interfaz

- [ ] 8.1 Crear el proyecto React, TypeScript y Vite con `node_modules` en un volumen de Docker, tokens de color claro y oscuro e identidad propia; verificar que `npm run build` pasa en el contenedor de Node
- [ ] 8.2 Crear el cliente de la API, los tipos, el seguimiento por SSE con consulta periódica de respaldo y el aviso "Sin conexión"; verificar con tests de los hooks y parando el contenedor
- [ ] 8.3 Implementar el inicio (enlace, vista previa, opciones, coste y últimas sesiones); verificar los escenarios de envío de `web-ui`
- [ ] 8.4 Implementar la pantalla de sesión durante el análisis (fase, progreso, cancelar y reintentar); verificar con el motor con guion en estados normal, en espera y fallido
- [ ] 8.5 Implementar el tracklist (resumen, filas, enlaces al minuto, "Por revisar" y edición en la fila); verificar edición, confirmación, borrado con deshacer y restauración
- [ ] 8.6 Implementar copiar, exportar, reanalizar y borrar; verificar los avisos de confirmación y el contenido del portapapeles
- [ ] 8.7 Implementar el archivo con búsqueda, filtros y paginación en la URL; verificar que volver atrás conserva el estado
- [ ] 8.8 Revisar accesibilidad y tamaños con Playwright y axe en un contenedor; verificar cero fallos graves, recorrido completo con teclado y ausencia de desplazamiento horizontal a 360 px

## 9. Imagen y comprobación final

- [ ] 9.1 Crear el `Dockerfile` por etapas, `docker-compose.yml` y `.dockerignore`; verificar arranque limpio, `healthy`, usuario sin privilegios, puerto solo en `127.0.0.1`, datos conservados al reconstruir y builds para arm64 y amd64
- [ ] 9.2 Escribir el README: uso, configuración, AudD, actualización, copia de seguridad, qué se envía a cada servicio y condiciones de las plataformas; verificar los comandos desde una copia limpia
- [ ] 9.3 Analizar tres sesiones reales elegidas con el usuario, una por plataforma y con tracklist conocido; anotar tiempo, aciertos, errores y límites recibidos, y ajustar los intervalos si hace falta
- [ ] 9.4 Llevar una de esas sesiones a FMH y buscar sus canciones en la biblioteca; verificar que el recorrido completo funciona
- [ ] 9.5 Actualizar la columna `clone` de `replica/features.csv`; verificar que todas las funciones `must` están en `yes`

## Workflow follow-up

- Archivar el cambio cuando el usuario lo dé por bueno, para crear las especificaciones vigentes en `openspec/specs/`.
