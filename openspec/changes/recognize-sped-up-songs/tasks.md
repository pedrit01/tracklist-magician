# Tasks

## 1. Reconocimiento

- [x] 1.1 Añadir a `core/sampling.py` las velocidades, su orden y el nuevo máximo de peticiones; verificar con tests el orden tras cada acierto y que el máximo cubre las dos pasadas
- [x] 1.2 Reconocer en `core/titles.py` las sesiones de otros DJ; verificar con las respuestas reales medidas y con canciones de nombre parecido
- [x] 1.3 Cortar fragmentos más lentos en `sources/audio.py`; verificar con un tono que baja la frecuencia, que el fragmento sigue durando 12 segundos y que empieza en su minuto
- [x] 1.4 Probar las velocidades en `web/jobs.py`; verificar todos los escenarios de la especificación con un motor simulado que solo reconoce a una velocidad

## 2. Estimaciones

- [x] 2.1 Actualizar el máximo en `engine_catalog.py` y añadir `requests_per_clip` a la API y al panel de progreso; verificar que AudD no cambia de coste y el tiempo restante con dos peticiones por fragmento
- [x] 2.2 Actualizar los tiempos del README

## 3. Comprobación real

- [x] 3.1 Medir todas las velocidades en fragmentos seguidos de otra sesión de cantado y de una de gabber; elegir con esos datos cómo recordar la velocidad y anotarlo en `design.md`
- [x] 3.2 Analizar con la aplicación un tramo de una sesión de cantado con tracklist conocido; anotar aciertos, errores, peticiones y tiempo

## Workflow follow-up

- Archivar este cambio después de `add-dj-set-tracklists`, porque modifica sus requisitos.
