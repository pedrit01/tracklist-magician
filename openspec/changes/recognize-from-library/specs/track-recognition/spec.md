# Spec Delta

## ADDED Requirements

### Requirement: Buscar primero en la biblioteca
Si hay canciones indexadas, cada pasada SHALL buscar todos sus fragmentos en la biblioteca, a su velocidad y un 12 % más lentos. Al motor SHALL preguntarse solo por los que la biblioteca no haya reconocido. Un fallo de la biblioteca MUST NOT detener el análisis, que SHALL seguir con el motor.

#### Scenario: Parte de la sesión está en la biblioteca
- **WHEN** la biblioteca reconoce 90 de los 160 fragmentos de una sesión
- **THEN** el motor solo recibe los otros 70

#### Scenario: Tema acelerado
- **WHEN** el DJ pone un 20 % más rápido un tema de la biblioteca
- **THEN** se reconoce igualmente

#### Scenario: Biblioteca vacía
- **WHEN** no hay ninguna canción indexada
- **THEN** el análisis es el mismo que sin esta función

#### Scenario: La búsqueda falla
- **WHEN** el índice no se puede leer
- **THEN** el análisis continúa preguntando al motor por todos los fragmentos

### Requirement: Fragmentos en silencio
Un fragmento con más de 5 segundos de silencio MUST NOT buscarse en la biblioteca ni enviarse al motor. SHALL contar como analizado y sin reconocer.

#### Scenario: La sesión acaba en silencio
- **WHEN** los dos últimos minutos de una sesión no tienen sonido, y hay canciones en la biblioteca que también acaban en silencio
- **THEN** no se reconoce ninguna canción en ellos y no se hacen peticiones

#### Scenario: Pausa dentro de una canción
- **WHEN** una canción de la biblioteca se reconoce antes y después de un fragmento en silencio
- **THEN** ese fragmento también es de la canción

### Requirement: Aceptar una canción de la biblioteca
Una coincidencia SHALL aceptarse si varios fragmentos, separados 90 segundos como máximo, caen en el mismo archivo y avanzan en él al ritmo de la sesión, o si la de un solo fragmento es muy clara. Los fragmentos que queden entre dos aceptados SHALL ser de la misma canción, salvo que otra aceptada coincida en ellos. Si coinciden varias, SHALL ganar la más clara en cada fragmento.

#### Scenario: Coincidencia floja y suelta
- **WHEN** un solo fragmento se parece un poco a un archivo
- **THEN** no se acepta y se pregunta al motor

#### Scenario: Coincidencias que no avanzan
- **WHEN** dos fragmentos separados 30 segundos caen en el mismo segundo del mismo archivo, porque comparten un bucle
- **THEN** no cuentan como la misma canción

#### Scenario: Fragmento perdido en medio
- **WHEN** se reconocen los fragmentos de 04:00 y 05:00, y no el de 04:30
- **THEN** los tres son de la misma canción

#### Scenario: Mezcla entre dos temas
- **WHEN** en un fragmento suenan a la vez el final de un tema y el principio del siguiente, y los dos están aceptados
- **THEN** es del que coincide con más claridad

#### Scenario: La misma canción en varios archivos
- **WHEN** una canción está en tres recopilatorios, con el título escrito de formas parecidas
- **THEN** hay una sola entrada, con el archivo que más coincide

### Requirement: Combinar la biblioteca y el motor
Una detección de la biblioteca y otra del motor SHALL ser de la misma canción si tienen algún artista en común y el título, sin la versión, es igual o casi igual. La entrada SHALL usar los datos de la biblioteca, que indican el archivo exacto.

#### Scenario: El motor da otra versión
- **WHEN** la biblioteca reconoce "Ian Van Dahl - Reason (Extended Mix)" y el motor, en el fragmento siguiente, "Ian Van Dahl - Reason"
- **THEN** hay una sola entrada, "Reason", versión "Extended Mix", con su archivo

#### Scenario: Escrita de otra forma
- **WHEN** el motor responde "BossMa - Cha Wi Cha" y después la biblioteca reconoce "BossMa - Chawicha"
- **THEN** hay una sola entrada, desde el fragmento que reconoció el motor

## MODIFIED Requirements

### Requirement: Segunda pasada en los huecos
Tras la pasada principal, el sistema SHALL volver a probar una sola vez los tramos sin identificar, con fragmentos situados a medio camino entre los ya probados. Cada uno SHALL buscarse en la biblioteca y, si no aparece, hacer una sola petición al motor, a la velocidad recordada, porque en esos tramos ya han fallado todas las velocidades. Los fragmentos nuevos SHALL servir también para aceptar coincidencias de la biblioteca que en la primera pasada no bastaban.

#### Scenario: Hueco resuelto
- **WHEN** un tramo sin identificar tiene un fragmento intermedio que el motor reconoce
- **THEN** la canción aparece en el tracklist

#### Scenario: Hueco resuelto con la biblioteca
- **WHEN** un fragmento de la primera pasada coincidía poco con un archivo y el intermedio coincide con el mismo, donde toca
- **THEN** los dos fragmentos son de esa canción

#### Scenario: Sesión sin huecos
- **WHEN** la pasada principal no deja tramos sin identificar
- **THEN** no se hacen más peticiones

#### Scenario: Máximo de peticiones con Shazam
- **WHEN** Shazam no reconoce nada en una sesión de 1 hora con precisión `normal`
- **THEN** se hacen como mucho 480 peticiones: 360 en la pasada principal y 120 en la segunda

### Requirement: Minuto y confianza
Cada entrada SHALL tener como minuto el comienzo del primer fragmento que la reconoció. Su confianza SHALL ser `sure` con dos o más detecciones, o con una sola si es de la biblioteca. En los demás casos SHALL ser `doubtful`.

#### Scenario: Primera detección
- **WHEN** una canción se reconoce en los fragmentos de 04:30, 05:00 y 05:30
- **THEN** su minuto es 04:30 y su confianza es `sure`

#### Scenario: Una sola detección
- **WHEN** el motor solo reconoce una canción en un fragmento
- **THEN** su confianza es `doubtful`

#### Scenario: Una sola detección de la biblioteca
- **WHEN** una canción de la biblioteca se acepta con un solo fragmento
- **THEN** su confianza es `sure`
