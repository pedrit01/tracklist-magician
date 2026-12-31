# Spec Delta

## Purpose

Convertir el audio de una sesión en una lista ordenada de canciones con su minuto y su confianza, con un motor de reconocimiento intercambiable y sin abusar de los servicios externos.

## ADDED Requirements

### Requirement: Muestreo de la sesión
El sistema SHALL reconocer fragmentos de 12 segundos repartidos por toda la sesión a un intervalo fijo según la precisión elegida: `fast` cada 60 segundos, `normal` cada 30 (por defecto) y `thorough` cada 15.

#### Scenario: Precisión normal
- **WHEN** se analiza una sesión de 2 horas con precisión `normal`
- **THEN** la pasada principal procesa 240 fragmentos

#### Scenario: Final de la sesión
- **WHEN** el último fragmento tendría menos de 12 segundos de audio
- **THEN** se adelanta para que esté completo y no se envía un fragmento más corto

#### Scenario: Audio más corto que un fragmento
- **WHEN** la sesión dura menos de 12 segundos
- **THEN** el análisis se rechaza indicando que es demasiado corta

### Requirement: Segunda pasada en los huecos
Tras la pasada principal, el sistema SHALL volver a probar una sola vez los tramos sin identificar, con fragmentos situados a medio camino entre los ya probados.

#### Scenario: Hueco resuelto
- **WHEN** un tramo sin identificar tiene un fragmento intermedio que el motor reconoce
- **THEN** la canción aparece en el tracklist

#### Scenario: Sesión sin huecos
- **WHEN** la pasada principal no deja tramos sin identificar
- **THEN** no se hacen más peticiones

### Requirement: Motor intercambiable
El usuario SHALL poder elegir el motor en cada análisis entre los disponibles. Shazam SHALL ser el predeterminado y no necesitar configuración. AudD SHALL estar disponible solo si hay una clave configurada. El tracklist MUST indicar con qué motor se hizo.

#### Scenario: Sin clave de AudD
- **WHEN** no hay clave configurada
- **THEN** AudD aparece como no disponible con la explicación de cómo activarlo, y pedirlo por la API devuelve 422

#### Scenario: Mismo resultado con cualquier motor
- **WHEN** se analiza una sesión con uno u otro motor
- **THEN** el tracklist tiene los mismos campos y se puede corregir y exportar igual

### Requirement: Coste de los motores de pago
Antes de lanzar un análisis con un motor de pago, el sistema SHALL mostrar el máximo de peticiones y su coste estimado. El análisis MUST NOT superar el tope de peticiones configurado.

#### Scenario: Estimación previa
- **WHEN** el usuario elige AudD para una sesión de 1 hora con precisión `normal` y el precio configurado es 5 $ por 1.000 peticiones
- **THEN** ve que la pasada principal son 120 peticiones, 0,60 $, y el máximo contando la segunda pasada

#### Scenario: Por encima del tope
- **WHEN** el máximo de peticiones supera el tope configurado
- **THEN** no se puede lanzar y se sugiere una precisión menor

### Requirement: Respetar los límites del motor
El sistema SHALL espaciar las peticiones según el intervalo mínimo configurado para el motor. Si este indica que hay demasiadas, SHALL esperar cada vez más antes de repetir, respetando el tiempo de espera que indique la respuesta.

#### Scenario: Límite puntual
- **WHEN** el motor rechaza una petición por exceso y acepta la siguiente tras la espera
- **THEN** el análisis continúa sin perder ese fragmento y el progreso indica que está esperando

#### Scenario: Límite persistente
- **WHEN** el motor sigue rechazando el mismo fragmento durante más de 5 minutos
- **THEN** el análisis falla indicando que el motor está limitando las peticiones, y conserva lo ya reconocido para el reintento

### Requirement: Distinguir fallo de no reconocido
Un fragmento que el motor no reconoce y uno que no se ha podido consultar MUST tratarse de forma distinta. Los errores SHALL reintentarse, y el análisis SHALL fallar si más del 10 % de los fragmentos acaban en error.

#### Scenario: Error de red puntual
- **WHEN** un fragmento falla por un corte de red y el reintento funciona
- **THEN** el resultado es el mismo que si no hubiera fallado

#### Scenario: Motor caído
- **WHEN** el motor no responde a ningún fragmento
- **THEN** el análisis termina como `failed`, no como una sesión sin canciones

#### Scenario: Clave no válida
- **WHEN** AudD rechaza la clave
- **THEN** el análisis falla en el primer rechazo, sin más peticiones, e indica que hay que revisar la clave

### Requirement: Unir detecciones de la misma canción
Las detecciones de una misma canción SHALL formar una sola entrada cuando entre ellas no haya otra canción confirmada ni un tramo sin identificar. Dos detecciones son de la misma canción si coincide su identificador en el motor, o bien el título y la versión, con al menos un artista en común, sin distinguir mayúsculas, tildes ni signos. La marca `[Mixed]` del final de un título SHALL ignorarse.

#### Scenario: Canción larga
- **WHEN** ocho fragmentos seguidos devuelven la misma canción
- **THEN** el tracklist tiene una entrada con ocho detecciones

#### Scenario: Fragmento perdido en medio
- **WHEN** la secuencia es A, A, sin resultado, A
- **THEN** hay una sola entrada de A

#### Scenario: Suena dos veces
- **WHEN** una canción suena al principio y otra vez una hora después, con otras en medio
- **THEN** hay dos entradas

#### Scenario: Misma canción con dos identificadores
- **WHEN** el motor devuelve "Bossma 7 - Heroes" en dos fragmentos seguidos con identificadores distintos
- **THEN** hay una sola entrada con dos detecciones

#### Scenario: Mismo título con otros artistas
- **WHEN** el motor devuelve "Fred again.. & Delilah Montagu - Delilah" y en el fragmento siguiente "Fred again.. - Delilah [Mixed]"
- **THEN** hay una sola entrada, sin la marca `[Mixed]`

#### Scenario: Mismo título sin artistas en común
- **WHEN** se detecta "Bossma 7 - Heroes" y después "David Bowie - Heroes"
- **THEN** son dos entradas distintas

#### Scenario: Versiones distintas
- **WHEN** se detecta "Heroes" y después "Heroes (DJ Juanma Remix)"
- **THEN** son dos entradas distintas

### Requirement: Descartar detecciones aisladas
Una detección única rodeada a ambos lados por la misma canción SHALL quedar fuera del tracklist, porque los motores a veces responden con una canción equivocada.

#### Scenario: Falso positivo
- **WHEN** la secuencia es A, A, B, A, A
- **THEN** el tracklist solo contiene A, con una entrada

#### Scenario: Mezcla entre dos canciones
- **WHEN** la secuencia es A, A, B, C, C
- **THEN** B aparece como canción dudosa, porque está entre dos canciones distintas

### Requirement: Minuto y confianza
Cada entrada SHALL tener como minuto el comienzo del primer fragmento que la reconoció. Su confianza SHALL ser `sure` con dos o más detecciones y `doubtful` con una sola.

#### Scenario: Primera detección
- **WHEN** una canción se reconoce en los fragmentos de 04:30, 05:00 y 05:30
- **THEN** su minuto es 04:30 y su confianza es `sure`

#### Scenario: Una sola detección
- **WHEN** una canción solo se reconoce en un fragmento
- **THEN** su confianza es `doubtful`

### Requirement: Tramos sin identificar
El sistema SHALL añadir una entrada sin identificar por cada intervalo de 90 segundos o más sin ninguna canción reconocida, incluidos el principio y el final de la sesión.

#### Scenario: Hueco entre canciones
- **WHEN** no se reconoce nada entre 20:12 y 24:00
- **THEN** el tracklist muestra un tramo sin identificar con esos límites

#### Scenario: Hueco corto
- **WHEN** pasan 48 segundos entre dos canciones reconocidas
- **THEN** no se añade ningún tramo
