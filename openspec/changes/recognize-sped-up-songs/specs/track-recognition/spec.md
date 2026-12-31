# Spec Delta

## ADDED Requirements

### Requirement: Canciones aceleradas
Si un motor gratuito no reconoce un fragmento de la pasada principal, el sistema SHALL volver a probarlo un 6 % y un 12 % más lento, bajando a la vez la velocidad y el tono. SHALL parar en cuanto una velocidad dé una canción. Con un motor de pago MUST NOT hacerse más de una petición por fragmento, sin contar los reintentos por error.

#### Scenario: Tema acelerado
- **WHEN** el motor no reconoce un fragmento a su velocidad y sí un 6 % más lento
- **THEN** la canción aparece en el tracklist con el minuto en el que suena en la sesión

#### Scenario: Se reconoce a la primera
- **WHEN** el motor reconoce un fragmento a su velocidad
- **THEN** no se hacen más peticiones por él

#### Scenario: Ninguna velocidad funciona
- **WHEN** el motor no reconoce el fragmento a ninguna de las tres velocidades
- **THEN** el fragmento cuenta como no reconocido y el análisis sigue

#### Scenario: Una sola detección ralentizada
- **WHEN** una canción solo se reconoce en un fragmento, y ralentizado
- **THEN** su confianza es `doubtful`

#### Scenario: Motor de pago
- **WHEN** se analiza con un motor de pago
- **THEN** el máximo de peticiones y el coste no cambian por este requisito

### Requirement: Recordar la velocidad
Cada fragmento SHALL empezar por la última velocidad que dio la misma canción que la detección anterior, porque un DJ suele acelerar igual los temas seguidos. Mientras no haya ninguna, SHALL empezar por la velocidad original.

#### Scenario: Sesión acelerada
- **WHEN** dos fragmentos seguidos del mismo tema se han reconocido un 12 % más lentos
- **THEN** los siguientes de ese tema se reconocen con una sola petición

#### Scenario: Canción equivocada suelta
- **WHEN** un fragmento ralentizado da una canción distinta de la que suena antes y después
- **THEN** el fragmento siguiente empieza por la misma velocidad que antes

#### Scenario: Cambio de tema
- **WHEN** el tema siguiente suena a su velocidad original
- **THEN** se reconoce igualmente al probar las demás velocidades

### Requirement: Descartar sesiones de otros DJ
Una respuesta del motor que nombra una sesión o una mezcla de varias canciones SHALL tratarse como no reconocida. Se considera así si el título o el artista contienen `sesión`, `b2b`, `dj set`, `liveset`, `podcast` o `megamix` como palabras completas, o si el título empieza por el nombre del artista seguido de `set`.

#### Scenario: Sesión de otro DJ
- **WHEN** el motor responde "B-GORMOR - B-GORMOR SET VULKAN X MR"
- **THEN** no aparece en el tracklist y se prueba la velocidad siguiente

#### Scenario: Mezcla comercial
- **WHEN** el motor responde "Various Artists - Radio Promo Megamix"
- **THEN** no aparece en el tracklist y se prueba la velocidad siguiente

#### Scenario: Canción con una palabra parecida
- **WHEN** el motor responde "Quevedo - Bzrp Music Sessions, Vol. 52" o "Robyn - Set Me Free"
- **THEN** la canción se conserva

## MODIFIED Requirements

### Requirement: Segunda pasada en los huecos
Tras la pasada principal, el sistema SHALL volver a probar una sola vez los tramos sin identificar, con fragmentos situados a medio camino entre los ya probados. Cada uno SHALL hacer una sola petición, a la velocidad recordada, porque en esos tramos ya han fallado todas las velocidades.

#### Scenario: Hueco resuelto
- **WHEN** un tramo sin identificar tiene un fragmento intermedio que el motor reconoce
- **THEN** la canción aparece en el tracklist

#### Scenario: Sesión sin huecos
- **WHEN** la pasada principal no deja tramos sin identificar
- **THEN** no se hacen más peticiones

#### Scenario: Máximo de peticiones con Shazam
- **WHEN** Shazam no reconoce nada en una sesión de 1 hora con precisión `normal`
- **THEN** se hacen como mucho 480 peticiones: 360 en la pasada principal y 120 en la segunda
