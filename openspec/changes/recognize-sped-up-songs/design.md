# Design

## Context

Shazam busca por huella y solo tolera cambios pequeños de velocidad. En hardcore y newstyle los DJ aceleran los temas más que eso. `add-dj-set-tracklists` hace una petición por fragmento y una segunda pasada en los huecos.

## Goals / Non-Goals

**Goals:** reconocer los temas acelerados sin que las sesiones que ya se reconocen bien tarden más.

**Non-Goals:** averiguar la velocidad exacta de cada tema, usar el tracklist de la descripción o probar varias velocidades con motores de pago.

## Mediciones

El 30 de diciembre de 2026, con Shazam y fragmentos de 12 s, comparando con el tracklist publicado por el autor.

Fragmentos sueltos, ralentizados solo si fallaban (11 por sesión):

| sesión | a su velocidad | con las tres |
| --- | --- | --- |
| Newstyle cantado (DjZero, 2016) | 3 | 11 |
| Hardstyle 2008-2011 | 11 | 11 |
| Hardcore vocal | 10 | 10 |
| Gabber clásico | 6 | 6 |

Fragmentos seguidos cada 30 s, a todas las velocidades:

| sesión | original | -6 % | -12 % | +6 % |
| --- | --- | --- | --- | --- |
| Cantaditas de los 2000 (30) | 21 bien, 2 mal | 28 bien, 2 mal | 8 bien, 8 mal | sin medir |
| Gabber (12) | 3 | 9 | 0 | 0, y 1 mal |

En el gabber se cuentan canciones que encajan entre fragmentos seguidos; no se ha contrastado cada una con la lista.

Con la aplicación completa, los 15 primeros minutos de la sesión de DjZero, con precisión normal: 14 minutos, 30 fragmentos y 1,5 peticiones por fragmento. Encontró 5 de las 7 canciones de la lista que suenan en ese tramo, todas como seguras (en *Fantasy*, con otro artista). Añadió 4 equivocadas, todas dudosas. Faltan la primera, en la introducción, y *Put It To The Music*.

## Decisions

### 1. Tres velocidades: original, 0,94 y 0,88
La primera es la que menos se equivoca donde no hay aceleración, 0,94 es la que más recupera y 0,88 hace falta en algunas sesiones: 5 de los 8 fragmentos recuperados de la primera medición. Acelerar no recuperó nada.

### 2. Frenar como un plato
`asetrate` baja a la vez velocidad y tono, que es como aceleran los DJ de vinilo y como se midió. El fragmento sigue durando 12 s, la ventana de Shazam, así que abarca menos segundos de la sesión y no se sale de ella.

### 3. Recordar la velocidad solo si se repite la canción
Empezar por la que funciona ahorra casi todas las peticiones de más. Con un solo acierto bastaría en las sesiones medidas, pero 0,88 dio una canción equivocada en 8 de 30 fragmentos: un acierto falso haría empezar por ella el siguiente y encadenaría errores. Pedir la misma canción dos veces evita la mayoría, no todos (una se repitió), y cuesta una o dos peticiones por cambio de velocidad.

### 4. La segunda pasada, a una sola velocidad
Sus huecos ya han fallado a las tres. Limita el máximo a cuatro peticiones por fragmento en lugar de seis.

### 5. No guardar la velocidad
Al reintentar un análisis se vuelve a empezar por la original, que cuesta pocas peticiones. Así la base de datos no cambia.

### 6. Filtrar sesiones por palabras
Shazam tiene registradas sesiones enteras como si fueran canciones. Una lista corta de palabras completas evita descartar canciones reales, a cambio de dejar pasar alguna sesión con un nombre corriente.

## Risks / Trade-offs

- [Más velocidades, más canciones equivocadas] → Una detección única queda como dudosa, o se descarta si a ambos lados suena la misma canción.
- [Cada velocidad puede dar otra versión del mismo tema] → Al recordar la velocidad, los fragmentos seguidos usan la misma.
- [Una sesión que Shazam no conoce tarda hasta cuatro veces más] → Se avisa antes de analizar y el tiempo restante se calcula con el ritmo real.
- [Pocas sesiones medidas] → Las velocidades están en una sola constante y se pueden volver a medir.
