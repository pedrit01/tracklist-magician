# Spec Delta

## MODIFIED Requirements

### Requirement: Progreso en directo
El sistema SHALL emitir el progreso sin que el usuario recargue la página: la fase, el porcentaje descargado, el de la búsqueda en la biblioteca o los fragmentos procesados sobre el total, y el número de canciones encontradas.

#### Scenario: Durante el reconocimiento
- **WHEN** se han procesado 60 de 240 fragmentos
- **THEN** el progreso indica 60 de 240 y las canciones encontradas hasta el momento

#### Scenario: Durante la búsqueda en la biblioteca
- **WHEN** se han buscado en la biblioteca 120 de 240 fragmentos
- **THEN** el progreso indica esa fase y un 50 %

#### Scenario: Conexión interrumpida
- **WHEN** la página pierde la conexión y la recupera
- **THEN** muestra el estado actual del análisis, que ha seguido en marcha

### Requirement: Reintentar sin repetir
El usuario SHALL poder reintentar un análisis fallido o cancelado. Con el mismo motor y la misma precisión, el sistema MUST reutilizar los fragmentos ya respondidos por el motor y pedirle solo los que falten. La búsqueda en la biblioteca SHALL repetirse, porque dura poco y puede tener canciones nuevas.

#### Scenario: Fallo a mitad
- **WHEN** un análisis falla con 150 de 240 fragmentos respondidos y el usuario lo reintenta
- **THEN** se vuelve a descargar el audio y solo se envían al motor los 90 restantes

#### Scenario: Biblioteca ampliada entre medias
- **WHEN** el usuario indexa más canciones antes de reintentar
- **THEN** las que suenen en la sesión se reconocen, y sustituyen lo que dijo el motor en esos fragmentos
