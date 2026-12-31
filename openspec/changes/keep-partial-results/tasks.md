# Tasks

## 1. Servicio

- [x] 1.1 Separar los tramos sin analizar en `core/merging.py`; verificar los escenarios, también con la segunda pasada y con canciones de la biblioteca después del punto de parada
- [x] 1.2 Añadir la migración y guardar el tracklist mientras avanza el análisis; verificar fallo, cancelación, reinicio, reintento con y sin novedades, y qué tracklist se queda en cada caso
- [x] 1.3 Exponer en la API la parte analizada, los tramos y el motivo en el listado; verificar que un tracklist incompleto se corrige, se exporta y se encuentra al buscar

## 2. Interfaz

- [x] 2.1 Mostrar el tracklist en directo y el resultado de un análisis parado; verificar en el navegador, con axe, en claro y oscuro y a 360 píxeles
- [x] 2.2 Convertir el listado en el historial, con el resultado de cada sesión; verificar en el navegador
- [x] 2.3 Actualizar el README

## Workflow follow-up

- Archivar este cambio después de `add-dj-set-tracklists` y `recognize-from-library`, porque modifica sus requisitos.
