# Spec Delta

## Purpose

Guardar todas las sesiones analizadas y permitir encontrarlas después, también por las canciones que suenan en ellas.

## ADDED Requirements

### Requirement: Listado de sesiones
El sistema SHALL listar todas las sesiones, de la más reciente a la más antigua, con título, canal, plataforma, duración, estado, fecha, número de canciones y porcentaje identificado. El listado SHALL estar paginado.

#### Scenario: Más de una página
- **WHEN** hay 60 sesiones y la página es de 25
- **THEN** se muestran las 25 primeras, el total y la forma de ver las demás

#### Scenario: Sesiones sin terminar
- **WHEN** hay sesiones en cola, en curso o fallidas
- **THEN** aparecen en el listado con su estado

### Requirement: Búsqueda
El usuario SHALL poder buscar por el título y el canal de la sesión, y por el artista, el título y la versión de sus canciones. La búsqueda MUST ignorar mayúsculas, tildes y signos, y exigir todas las palabras escritas.

#### Scenario: Buscar por canción
- **WHEN** el usuario busca "angerfist"
- **THEN** aparecen las sesiones de Angerfist y aquellas en las que suena una canción suya, con la canción que coincide y su minuto

#### Scenario: Sin tildes
- **WHEN** el usuario busca "cancion magica"
- **THEN** se encuentra "Canción Mágica"

#### Scenario: Texto corregido
- **WHEN** el usuario ha corregido el título de una canción
- **THEN** la búsqueda encuentra el título corregido y no el original

#### Scenario: Caracteres especiales
- **WHEN** el usuario busca `100%` o `"; DROP`
- **THEN** se tratan como texto y la búsqueda no falla

### Requirement: Filtros y orden
El usuario SHALL poder filtrar por plataforma y por estado, y ordenar por fecha de análisis, título o duración. Los filtros SHALL combinarse con la búsqueda y conservarse en la dirección de la página.

#### Scenario: Combinar
- **WHEN** el usuario busca "2019" y filtra por Mixcloud
- **THEN** solo aparecen sesiones de Mixcloud que cumplen la búsqueda

#### Scenario: Volver atrás
- **WHEN** el usuario abre una sesión y vuelve al listado
- **THEN** la búsqueda, los filtros y la página siguen igual

### Requirement: Borrar una sesión
El usuario SHALL poder borrar una sesión con todos sus datos tras confirmarlo. Una sesión con un análisis en cola o en curso MUST NOT borrarse hasta cancelarlo.

#### Scenario: Borrado confirmado
- **WHEN** el usuario confirma el borrado
- **THEN** la sesión, su tracklist y sus detecciones desaparecen, y el mismo enlace se puede enviar como nuevo

#### Scenario: Análisis en curso
- **WHEN** se intenta borrar una sesión que se está analizando
- **THEN** la respuesta es 409 e indica que hay que cancelarlo antes

### Requirement: Conservación
Las sesiones terminadas SHALL conservarse hasta que el usuario las borre. El sistema MUST NOT eliminarlas por antigüedad.

#### Scenario: Sesión antigua
- **WHEN** ha pasado un año desde el análisis
- **THEN** la sesión sigue en el archivo
