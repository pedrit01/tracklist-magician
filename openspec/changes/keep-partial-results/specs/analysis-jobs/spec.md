# Spec Delta

## ADDED Requirements

### Requirement: Resultado de un análisis sin terminar
Mientras un análisis avanza, el sistema SHALL guardar como tracklist de la sesión lo reconocido hasta el momento, marcado como incompleto y con la parte del análisis que se ha hecho. Si el análisis falla, se cancela o se interrumpe, ese tracklist SHALL conservarse. Sin ningún fragmento respondido MUST NOT crearse un tracklist.

#### Scenario: Canción nueva durante el análisis
- **WHEN** se reconoce una canción y el análisis sigue
- **THEN** la canción ya está en el tracklist de la sesión

#### Scenario: Falla a mitad
- **WHEN** un análisis falla con 72 de 124 fragmentos respondidos y 6 canciones reconocidas
- **THEN** la sesión conserva un tracklist incompleto con esas 6 canciones, analizado al 58 %

#### Scenario: Reinicio
- **WHEN** el contenedor se reinicia con un análisis a medias
- **THEN** el análisis queda como fallido y la sesión conserva lo reconocido

#### Scenario: Falla la descarga
- **WHEN** el primer análisis de una sesión falla antes de responder ningún fragmento
- **THEN** la sesión no tiene tracklist y se muestra el motivo

#### Scenario: Otro análisis incompleto
- **WHEN** la sesión tiene un tracklist incompleto y empieza un análisis con otro motor o precisión
- **THEN** el anterior se conserva hasta que el nuevo llega al menos igual de lejos

## MODIFIED Requirements

### Requirement: Reintentar sin repetir
El usuario SHALL poder reintentar un análisis fallido o cancelado. Con el mismo motor y la misma precisión, el sistema MUST reutilizar los fragmentos ya respondidos por el motor y pedirle solo los que falten. La búsqueda en la biblioteca SHALL repetirse, porque dura poco y puede tener canciones nuevas.

#### Scenario: Fallo a mitad
- **WHEN** un análisis falla con 150 de 240 fragmentos respondidos y el usuario lo reintenta
- **THEN** se vuelve a descargar el audio y solo se envían al motor los 90 restantes

#### Scenario: Biblioteca ampliada entre medias
- **WHEN** el usuario indexa más canciones antes de reintentar
- **THEN** las que suenen en la sesión se reconocen, y sustituyen lo que dijo el motor en esos fragmentos

#### Scenario: Tracklist incompleto corregido
- **WHEN** el usuario ha corregido un tracklist incompleto y pide continuar el análisis
- **THEN** se le avisa de que las correcciones se perderán y solo se continúa si lo confirma

#### Scenario: El reintento no aporta nada
- **WHEN** el reintento falla antes de responder ningún fragmento nuevo
- **THEN** el tracklist incompleto sigue como estaba, con sus correcciones

### Requirement: Volver a analizar
El usuario SHALL poder analizar de nuevo una sesión, con otro motor o precisión. Un tracklist completo SHALL conservarse hasta que el análisis nuevo termine bien, y solo entonces MUST sustituirse.

#### Scenario: Reanálisis correcto
- **WHEN** el nuevo análisis termina como `completed`
- **THEN** la sesión muestra el tracklist nuevo

#### Scenario: Reanálisis fallido
- **WHEN** el nuevo análisis de una sesión con un tracklist completo falla o se cancela
- **THEN** la sesión sigue mostrando el tracklist anterior

#### Scenario: Hay correcciones manuales
- **WHEN** el usuario pide reanalizar un tracklist que ha corregido
- **THEN** se le avisa de que las correcciones se perderán y solo se continúa si lo confirma
