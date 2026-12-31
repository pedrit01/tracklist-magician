# Tasks

## 1. Núcleo

- [x] 1.1 Leer el tracklist en `core/published.py`; verificar con las descripciones reales de las sesiones medidas y con descripciones sin lista
- [x] 1.2 Combinarlo con lo reconocido en `core/combining.py`; verificar todos los escenarios de la especificación y que las entradas quedan en orden y sin solaparse

## 2. Servicio

- [x] 2.1 Guardar la descripción y la relación con la lista, con su migración; verificar que una base de datos anterior se actualiza sin perder datos
- [x] 2.2 Usar la lista en el análisis, y consultar la descripción que falte; verificar que un fallo no lo detiene
- [x] 2.3 Añadir `list_status` y `published_count` a la API; verificar corregir, restaurar y exportar

## 3. Interfaz y comprobación

- [x] 3.1 Mostrar la relación con la lista; verificar en el navegador, con axe, en claro y oscuro y a 360 píxeles
- [x] 3.2 Aplicarlo al resultado real de la sesión de DjZero y anotar qué mejora
- [x] 3.3 Explicarlo en el README
