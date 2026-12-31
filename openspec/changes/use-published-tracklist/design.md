# Design

## Context

yt-dlp ya devuelve la descripción junto al título. Las cuatro sesiones usadas para medir el reconocimiento la traen con el tracklist, cada una con otro formato: numerada con minuto delante, "Título - Artista" con el minuto detrás, y sin números ni minutos.

## Goals / Non-Goals

**Goals:** mejorar el resultado cuando hay lista y no cambiar nada cuando no la hay o no encaja.

**Non-Goals:** entender cualquier texto libre, consultar otras webs o reducir las peticiones al motor.

## Decisions

### 1. Guardar la descripción, no la lista leída
Mejorar el lector no exige volver a consultar la plataforma. `NULL` significa que no se ha consultado, y el texto vacío, que no tiene.

### 2. Dos funciones puras en `core`
`published.py` lee la lista y `combining.py` la une a las entradas de `build_entries`. El análisis las llama al final, así que el reconocimiento no cambia.

### 3. Alinear por orden
Se busca la mayor secuencia de canciones que aparecen en el mismo orden en los dos lados (subsecuencia común). Así se resuelven las repetidas y una coincidencia casual de título fuera de sitio no cambia el artista. Se prueba con "Artista - Título" y al revés, y gana la lectura con más coincidencias.

### 4. Desconfiar de la lista
Solo se usa entera si al menos dos canciones siguen su orden, o si trae minutos y no la contradicen tres canciones seguras. Si no, solo confirma las que coinciden en artista y título.

### 5. Proponer como dudosas
El motor no las ha oído. Quedan en "Por revisar" y la exportación permite dejarlas fuera. Al ocupar los tramos sin identificar cuentan en el porcentaje identificado.

## Comprobación con sesiones reales

El 30 de diciembre de 2026 se leyeron 13 descripciones de sesiones de hardcore, hardstyle y newstyle: 11 traen lista y se reconoció en todas. Solo una quedó a medias (5 de unas 22 canciones), porque separa la mayoría con dos espacios en lugar de un guion.

Aplicada a lo que Shazam reconoció en los 15 primeros minutos de la sesión de DjZero, con las 7 canciones de la lista que suenan en ese tramo:

| | antes | con la lista |
| --- | --- | --- |
| Canciones de la lista en el tracklist | 5 de 7 | 7 de 7, 2 propuestas |
| Con el artista correcto | 3 | 7 |
| Equivocadas sin señalar | 4 | 0 |

## Risks / Trade-offs

- [El autor se equivoca o usa una lista de otra sesión] → Nada se quita, las propuestas son dudosas y la lista se ignora si no encaja.
- [Minutos aproximados] → Se indica en cada fila y se pueden corregir.
- [Formatos que no se reconocen] → El resultado es el de antes.
