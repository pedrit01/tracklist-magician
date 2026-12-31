# Spec Delta

## Purpose

Permitir que los análisis, que duran varios minutos, se ejecuten en segundo plano, se puedan seguir y cancelar, y sobrevivan a los fallos sin repetir trabajo.

## ADDED Requirements

### Requirement: Estados del análisis
Cada análisis SHALL tener uno de estos estados: `queued`, `downloading`, `recognizing`, `completed`, `failed` o `cancelled`. Los tres últimos son finales. Un análisis fallido MUST guardar un motivo comprensible para el usuario.

#### Scenario: Recorrido normal
- **WHEN** se lanza un análisis y no hay errores
- **THEN** pasa por `queued`, `downloading`, `recognizing` y `completed`, en ese orden

#### Scenario: Sin ninguna canción reconocida
- **WHEN** el motor responde a todos los fragmentos pero no reconoce ninguno
- **THEN** el análisis termina como `completed` con toda la sesión sin identificar, no como `failed`

### Requirement: Cola en orden de llegada
Los análisis SHALL ejecutarse de uno en uno y en orden de llegada. El usuario SHALL poder enviar otras sesiones mientras haya una en curso.

#### Scenario: Tres sesiones seguidas
- **WHEN** el usuario envía tres sesiones
- **THEN** la primera empieza, y las otras muestran su posición en la cola

#### Scenario: Un fallo no detiene la cola
- **WHEN** el análisis en curso falla
- **THEN** empieza el siguiente de la cola

### Requirement: Progreso en directo
El sistema SHALL emitir el progreso sin que el usuario recargue la página: la fase, el porcentaje descargado o los fragmentos procesados sobre el total, y el número de canciones encontradas.

#### Scenario: Durante el reconocimiento
- **WHEN** se han procesado 60 de 240 fragmentos
- **THEN** el progreso indica 60 de 240 y las canciones encontradas hasta el momento

#### Scenario: Conexión interrumpida
- **WHEN** la página pierde la conexión y la recupera
- **THEN** muestra el estado actual del análisis, que ha seguido en marcha

### Requirement: Cancelar
El usuario SHALL poder cancelar un análisis en cola o en curso. Tras cancelar MUST NOT iniciarse ninguna petición nueva al motor, y el análisis SHALL detenerse en 30 segundos como máximo.

#### Scenario: Cancelar en curso
- **WHEN** el usuario cancela durante el reconocimiento
- **THEN** el estado pasa a `cancelled`, se borra el audio y empieza el siguiente de la cola

#### Scenario: Cancelar uno terminado
- **WHEN** se pide cancelar un análisis ya terminado
- **THEN** la respuesta es 409 y el análisis no cambia

### Requirement: Reintentar sin repetir
El usuario SHALL poder reintentar un análisis fallido o cancelado. Con el mismo motor y la misma precisión, el sistema MUST reutilizar los fragmentos ya respondidos y pedir solo los que falten.

#### Scenario: Fallo a mitad
- **WHEN** un análisis falla con 150 de 240 fragmentos respondidos y el usuario lo reintenta
- **THEN** se vuelve a descargar el audio y solo se envían al motor los 90 restantes

### Requirement: Volver a analizar
El usuario SHALL poder analizar de nuevo una sesión terminada, con otro motor o precisión. El tracklist anterior SHALL conservarse hasta que el nuevo termine bien, y solo entonces MUST sustituirse.

#### Scenario: Reanálisis correcto
- **WHEN** el nuevo análisis termina como `completed`
- **THEN** la sesión muestra el tracklist nuevo

#### Scenario: Reanálisis fallido
- **WHEN** el nuevo análisis falla o se cancela
- **THEN** la sesión sigue mostrando el tracklist anterior

#### Scenario: Hay correcciones manuales
- **WHEN** el usuario pide reanalizar un tracklist que ha corregido
- **THEN** se le avisa de que las correcciones se perderán y solo se continúa si lo confirma

### Requirement: Recuperación tras un reinicio
Al arrancar, el sistema SHALL marcar como `failed` el análisis que quedó a medias, con el motivo de la interrupción, y SHALL continuar con los que estaban en cola conservando su orden.

#### Scenario: Reinicio con trabajo pendiente
- **WHEN** el contenedor se reinicia con un análisis en curso y dos en cola
- **THEN** el primero queda como fallido y se puede reintentar, y los otros dos se ejecutan
