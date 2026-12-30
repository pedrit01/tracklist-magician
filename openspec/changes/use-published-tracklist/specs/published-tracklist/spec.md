# Spec Delta

## Purpose

Aprovechar el tracklist que el autor publica en la descripción de su sesión para confirmar, corregir y completar lo que reconoce el motor.

## ADDED Requirements

### Requirement: Leer el tracklist de la descripción
El sistema SHALL buscar en la descripción el grupo de líneas más largo con la forma "Artista - Título", con o sin número y con o sin minuto al principio o al final. SHALL considerarlo un tracklist si tiene al menos 3 canciones. Las líneas con enlaces MUST NOT contar.

#### Scenario: Lista con número, minuto y año
- **WHEN** una línea es "03. 04:25 Tatact – Seiv Mai Nait (2010)"
- **THEN** es "Seiv Mai Nait" de "Tatact", en el minuto 04:25

#### Scenario: Título antes que artista
- **WHEN** la lista escribe "Skydivin' (Vocal mix) - Darren Styles" y lo reconocido encaja mejor en ese orden
- **THEN** el artista es "Darren Styles"

#### Scenario: Canción desconocida para el autor
- **WHEN** una línea es "12:30 ID - ID"
- **THEN** no se propone ninguna canción en ese minuto

#### Scenario: Descripción sin tracklist
- **WHEN** la descripción solo tiene texto, enlaces y etiquetas
- **THEN** el resultado es el mismo que sin esta función

#### Scenario: Minutos imposibles
- **WHEN** algún minuto supera la duración de la sesión o la lista no va en orden
- **THEN** no se usan los minutos, solo el orden

### Requirement: Confirmar lo reconocido
Una canción reconocida que esté en la lista SHALL tener confianza `sure`, aunque solo tenga una detección. Dos canciones son la misma si coincide el título, sin contar signos, espacios ni paréntesis, o si comparten artista y el título es casi igual. Si solo coincide el título, la canción MUST ocupar el lugar que le toca en el orden de la lista.

#### Scenario: Una sola detección
- **WHEN** "Exotica - What Is Love" se reconoce una vez y está en la lista
- **THEN** su confianza es `sure`

#### Scenario: Escrita de otra forma
- **WHEN** el motor responde "Boss Ma - Cha Wi Cha" y la lista dice "Bossma - Chawicha"
- **THEN** se consideran la misma canción

#### Scenario: Otro artista
- **WHEN** el motor responde "Craigy B - Fantasy" y en ese lugar la lista dice "Empyre - Fantasy"
- **THEN** el artista pasa a ser "Empyre" y se quitan el sello, el ISRC, la carátula y el enlace de la otra grabación

#### Scenario: Recopilatorio
- **WHEN** el motor responde con el artista "Various Artists" y el título está en la lista
- **THEN** se usa el artista de la lista y se conservan los demás datos

### Requirement: Señalar lo que no está en la lista
Si la lista encaja con lo reconocido, las canciones que no estén en ella SHALL señalarse. MUST NOT quitarse ni cambiar de confianza, porque el autor puede haberse dejado alguna.

#### Scenario: Detección equivocada
- **WHEN** se reconoce una canción que no está en la lista
- **THEN** sigue en el tracklist, señalada

#### Scenario: Lista parcial
- **WHEN** la lista tiene menos de la mitad de canciones que las reconocidas
- **THEN** no se señala ninguna

### Requirement: Proponer lo que falta
Las canciones de la lista que no se hayan reconocido SHALL añadirse como `doubtful`, con cero detecciones. Su minuto SHALL ser el de la lista. Si no lo tiene, SHALL ser aproximado, repartiendo las que faltan entre la canción anterior y la siguiente, desde el primer tramo sin identificar que haya entre ellas, y SHALL indicarse. Las propuestas SHALL ocupar los tramos sin identificar en los que caen.

#### Scenario: Con minuto
- **WHEN** la lista sitúa en 04:25 una canción que no se ha reconocido
- **THEN** aparece en 04:25 como propuesta

#### Scenario: Sin minuto
- **WHEN** falta una canción entre dos reconocidas que acaban en 11:42 y empiezan en 13:30
- **THEN** aparece en 11:42 con el minuto marcado como aproximado

#### Scenario: Tramo sin identificar
- **WHEN** falta una canción entre dos reconocidas y entre ellas hay un tramo sin identificar desde 05:12
- **THEN** aparece en 05:12, aunque la anterior acabe antes

#### Scenario: Lista sin minutos que no encaja
- **WHEN** la lista no tiene minutos y menos de dos canciones reconocidas siguen su orden
- **THEN** no se propone ninguna

#### Scenario: Lista de otra cosa
- **WHEN** hay tres o más canciones seguras y ninguna está en la lista
- **THEN** la lista no se usa

### Requirement: La lista no sustituye al usuario
Al corregir una canción SHALL desaparecer su relación con la lista, y al restaurarla SHALL volver. Un fallo al consultar la descripción MUST NOT impedir el análisis.

#### Scenario: Corregir una propuesta
- **WHEN** el usuario cambia el título de una canción propuesta
- **THEN** queda como corregida, sin indicación de la lista

#### Scenario: Sesión guardada antes de esta función
- **WHEN** se vuelve a analizar una sesión sin descripción guardada
- **THEN** se consulta antes de empezar y, si falla, el análisis sigue sin ella
