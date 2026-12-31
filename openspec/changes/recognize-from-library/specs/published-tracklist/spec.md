# Spec Delta

## MODIFIED Requirements

### Requirement: Confirmar lo reconocido
Una canción reconocida que esté en la lista SHALL tener confianza `sure`, aunque solo tenga una detección. Dos canciones son la misma si coincide el título, sin contar signos, espacios ni paréntesis, o si comparten artista y el título es casi igual. Si solo coincide el título, la canción MUST ocupar el lugar que le toca en el orden de la lista. Una canción de la biblioteca SHALL conservar sus datos, porque la grabación es la de ese archivo aunque la lista escriba otro artista; solo si el archivo no dice el artista, o es un recopilatorio, SHALL tomarse el de la lista.

#### Scenario: Una sola detección
- **WHEN** "Exotica - What Is Love" se reconoce una vez y está en la lista
- **THEN** su confianza es `sure`

#### Scenario: Escrita de otra forma
- **WHEN** el motor responde "Boss Ma - Cha Wi Cha" y la lista dice "Bossma - Chawicha"
- **THEN** se consideran la misma canción

#### Scenario: Otro artista
- **WHEN** el motor responde "Craigy B - Fantasy" y en ese lugar la lista dice "Empyre - Fantasy"
- **THEN** el artista pasa a ser "Empyre" y se quitan el sello, el ISRC, la carátula y el enlace de la otra grabación

#### Scenario: Otro artista en una canción de la biblioteca
- **WHEN** la biblioteca reconoce "Da Tekno Warriors - Turntable Psycho" y en ese lugar la lista dice "Da Warrior - Turntable Psycho"
- **THEN** su confianza es `sure` y se conservan el artista y el archivo

#### Scenario: Canción de la biblioteca sin artista
- **WHEN** el archivo reconocido no dice el artista de "Unnamed" y en ese lugar la lista dice "DJD - Unnamed"
- **THEN** el artista es "DJD" y se conserva el archivo

#### Scenario: Recopilatorio
- **WHEN** el motor responde con el artista "Various Artists" y el título está en la lista
- **THEN** se usa el artista de la lista y se conservan los demás datos
