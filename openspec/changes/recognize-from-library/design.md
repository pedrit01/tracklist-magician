# Design

## Context

La motivación está en `proposal.md`. Lo que condiciona el diseño:

- La música está en un disco externo, que a menudo no está conectado. Son 29.026 archivos de audio y 870 GB; recorrer la carpeta tarda 3 segundos.
- Los DJ aceleran los temas hasta un 20 %, y los mezclan entre sí. Un fragmento de 12 s puede tener dos canciones.
- Las etiquetas no son de fiar: 1.838 archivos solo tienen título, 966 ni eso, y algunas llevan notas de mezcla del usuario ("4-4t-1-2b") o el nombre de otra canción.
- Todo corre en Docker, sin GPU, con un solo proceso de Python.

## Goals / Non-Goals

**Goals:**

- Que una canción de la biblioteca sea de fiar: mejor no reconocerla que equivocarse.
- Que crear el índice no bloquee nada y se pueda interrumpir en cualquier momento.
- Que las reglas de nombres y de aceptación se prueben sin audio ni programas externos.

**Non-Goals:**

- Reconocer música que el usuario no tiene: de eso se encarga el motor.
- Detectar archivos movidos. Se indexan otra vez, a unos 2 segundos de procesador cada uno.
- Admitir otros programas de huella. Hay uno solo, detrás de una clase.

## Mediciones

El 30 y el 31 de diciembre de 2026, con nueve sesiones reales y fragmentos de 12 s cada 30 s.

**Reconocimiento.** Seis sesiones con tracklist publicado, 908 fragmentos, con la biblioteca completa (28.912 canciones) y las decisiones 4 y 5:

| sesión | fragmentos con canción | canciones de la lista |
| --- | --- | --- |
| Cantaditas remember | 183 de 186 | 20 de 20 |
| Cantaditas de los 2000 | 133 de 166 | 17 de 21 |
| Newstyle cantado (DjZero, 2016) | 91 de 135 | 23 de 31 |
| Early hardcore | 53 de 184 | 11 de 41 |
| Gabber clásico | 33 de 118 | 7 de 28 |
| Hardstyle 2008-2011 | 7 de 119 | 2 de 27 |

De los 500 fragmentos con canción, 493 son de la lista. Los otros 7 son dos temas que suenan y que faltan en ella: uno, porque el autor la publicó con un trozo cortado; el otro solo suena mezclado. Lo que no se reconoce es, sobre todo, música que el usuario no tiene.

El tamaño del índice apenas influye: con la misma regla y 1.863, 6.000 y 28.912 canciones se reconocían 491, 491 y 495 fragmentos.

**Silencio.** Fue el único origen de canciones equivocadas con la biblioteca completa: tres fragmentos del principio o del final de una sesión, en silencio, que se parecían a temas que también lo tienen. Con 5 s de silencio en el fragmento, la puntuación no pasa de 0,13; desde unos 8 s supera el umbral, y con 12 llega a 0,64. Con más de 5 s tampoco se reconoce ya la canción que suena, así que esos fragmentos no se buscan.

**Frente a Shazam**, en los mismos 75 fragmentos: Shazam acertó 64 y falló 5; la biblioteca acertó 39 y no falló ninguno. Shazam tarda unos 20 s por petición, más de una hora por sesión; la biblioteca, un par de minutos en total. En música actual y comercial, Shazam acertó 42 de 46. Por eso van los dos: la biblioteca primero y el motor para el resto.

**Con la aplicación completa**, preguntando a Shazam por lo que no está en la biblioteca, con precisión normal. No se perdió ningún fragmento:

| sesión | tiempo | peticiones a Shazam | canciones de la lista | equivocadas |
| --- | --- | --- | --- | --- |
| Cantaditas remember, 93 min | 2 min | 2 | 20 de 20 | 2 dudosas |
| Cantaditas de los 2000, 83 min | 12 min | 34 | 20 de 21 | 3 dudosas y 1 segura |
| Newstyle cantado, 68 min | 21 min | 60 | 27 de 31 | 1 dudosa |

La canción que falta en la segunda no llega a sonar, y las cuatro de la tercera salen como propuestas del autor. Todas las equivocadas vienen de Shazam. La que se dio por segura era una mezcla comercial de varios temas; desde entonces se descartan, como las sesiones de otros DJ. Las tres pruebas son anteriores a esa regla y a la del silencio.

**Crear el índice**, con 8 hilos y el equipo en uso: 3,3 canciones por segundo, 2 h 15 min para las últimas 26.556. En total son 28.912 canciones y 1,2 GB; 54 archivos quedaron fuera por su duración y 60 no se pueden leer: 59 están llenos de ceros y uno no tiene sonido. El archivo es algo mayor, porque no puede reutilizar espacio mientras alguien lo lee: un análisis durante la creación lo hizo crecer 13 MB, y una consulta de 12 minutos, casi 2 GB. Por eso se busca por tandas de pocos segundos.

**Quitar canciones** recorre todo el índice: 8,5 s con 9.000, tanto si se quitan 50 como 500.

**Buscar una sesión** con la biblioteca completa: 76 s para una de 83 minutos y 70 s para otra de 68.

**Ajustes de la regla.** Fragmentos reconocidos en las nueve sesiones según el umbral para uno solo. Los intermedios caen a medio camino de los demás y no se usaron para elegirlo:

| umbral | 1.320 fragmentos | 1.327 intermedios |
| --- | --- | --- |
| 0,30 | 735 | 715 |
| 0,25 | 743 | 722 |
| 0,20 | 752 | 732 |
| 0,16 | 762 | 743 |

Lo que añade 0,20 sobre 0,25 es correcto en las dos mitades: la misma canción está en los fragmentos de al lado. Con 0,16 ya aparece una que seguramente no suena. Con una separación máxima de 60, 90, 120 y 150 segundos se reconocen 737, 752, 754 y 758; se usa 90, el mismo límite que para los tramos sin identificar.

## Decisions

### 1. Olaf 4.3.1, como programa externo
Busca por huella acústica, tolera cambios de velocidad del 10 %, da el punto exacto del archivo y tiene binarios para `arm64` y `amd64`, sin dependencias. Se ejecuta como ffmpeg y yt-dlp: un subproceso que se puede matar y cuyo fallo no afecta al servicio.

Su licencia es AGPL-3.0. Al usarse como programa aparte no alcanza al código de la aplicación, pero la imagen incluye sus licencias y el README lo cita. El índice solo vale para la versión que lo creó: cambiarla obligará a vaciarlo, y ese cambio tendrá que hacerlo.

*Alternativas:* Panako, del mismo autor, necesita Java. Chromaprint está pensado para archivos enteros, no para trozos de una mezcla. Un servicio de pago con catálogo propio obligaría a subir la música.

### 2. La carpeta, por configuración
`docker-compose.yml` monta `/Volumes` en `/host/Volumes`, en solo lectura, como hace fake-music-hunter. Montar la carpeta de música directamente impediría arrancar con el disco desconectado. `TLM_MUSIC_DIR` lleva la ruta tal como la ve el usuario y la aplicación le antepone `/host`. En Linux, `TLM_DISKS_DIR` cambia la carpeta que se monta.

*Alternativa:* elegirla en la interfaz. Exige un explorador de carpetas para algo que se configura una vez.

### 3. Dos sitios: SQLite y Olaf
`library_files` guarda cada archivo con su ruta relativa, tamaño, fecha, etiquetas y estado (`pending`, `indexed`, `skipped` o `unreadable`). Su `id` es el identificador en Olaf y no se reutiliza. Un archivo que cambia recibe otro.

El orden de las escrituras hace que cualquier corte se arregle solo: al añadir, primero la fila `pending`, luego Olaf y luego `indexed`; al quitar, primero Olaf y luego la fila. Repetir una operación de Olaf no hace nada. Se ha comprobado matándolo a mitad: el índice queda válido y con todo lo que había anunciado.

Se guardan las etiquetas y no el nombre ya calculado. Así, mejorar la lectura de nombres no obliga a volver a leer 29.000 archivos.

### 4. Indexar por lotes, con poca prioridad
Cada lote lee las etiquetas y la duración con `ffprobe`, descarta muestras y mezclas y pasa el resto a `olaf store` con todos los procesadores menos dos y `nice`. Entre 30 segundos y 20 minutos caben todas las canciones: en una muestra de 2.400 archivos la más larga dura 17 minutos y las mezclas empiezan en 50.

Los archivos que Olaf rechaza, entre un 2 y un 4 %, se dejan para el final: se convierten con ffmpeg y se vuelven a intentar. En la prueba se recuperaron 11 de 12.

Con el disco lleno, Olaf dice que los archivos están dañados. Por eso se exigen 500 MB libres antes de cada lote, y cualquier error de su base de datos detiene la actualización y deja el lote pendiente. Lo mismo si la carpeta deja de estar disponible.

Al arrancar y al empezar cada actualización se comprueba que el índice sigue ahí. Si alguien lo ha borrado, todas las canciones vuelven a `pending`.

### 5. Qué se acepta como reconocido
Olaf da para cada fragmento varios candidatos con su puntuación, el punto del archivo y la velocidad. Un candidato suelto no es de fiar: los temas de estos estilos comparten bombos y bucles. La regla, en `core/library_runs.py`:

1. Los candidatos del mismo archivo se encadenan si están a 90 s como máximo y el avance en el archivo coincide con el de la sesión a la velocidad medida, con un 5 % de margen.
2. Se acepta una cadena de dos o más, o un candidato solo con 0,20 o más de puntuación.
3. Las cadenas con títulos iguales o parecidos, a menos de 90 s, son la misma canción en varios archivos. Se queda el nombre de la más larga.
4. Cada fragmento es de la canción que coincide en él con más puntuación. Si no coincide ninguna, de la que lo abarca.

Cada fragmento se busca a su velocidad y un 12 % más lento. Olaf cubre alrededor de un 10 % por cada lado, así que entre los dos llegan a temas un 25 % acelerados.

Los fragmentos con más de 5 s de silencio no se buscan ni se envían al motor: el silencio digital se parece mucho al de cualquier otro archivo. Se comprueba en el propio fragmento, ya cortado, buscando décimas de segundo por debajo de unos -60 dB.

### 6. Dónde encaja en el análisis
`JobManager` busca todas las posiciones de la pasada en la biblioteca, guarda como fragmentos las aceptadas y pregunta al motor por el resto. Los candidatos de la primera pasada se conservan para la segunda: un fragmento intermedio puede completar una cadena.

Lo que dice la biblioteca sustituye a una respuesta anterior del motor. La fase va en el progreso en memoria (`library_percent`) y no en `jobs.status`, que tiene una lista cerrada de valores y de la que dependen el archivo y los filtros.

### 7. Una canción, un archivo
`Match` añade `library_path`, la ruta relativa a la carpeta de música, que sigue valiendo si el disco cambia de nombre. Al unir una detección de la biblioteca con otra del motor se comparan sin la versión y admitiendo títulos casi iguales, porque el motor suele dar otra edición. Es la comparación que ya se usaba con la lista del autor, que pasa a `core/song_names.py`. Además, «da» y «tha» cuentan como «the»: en estos estilos el mismo tema aparece como «Put Da Needle On Da Record» y «Put The Needle On The Record».

Cuando la lista del autor nombra a otro artista, la canción de la biblioteca conserva el suyo: el título coincide y el archivo se sabe cuál es. Con el motor es al revés, porque suele confundir grabaciones distintas con el mismo título.

`library_path` se conserva al corregir el nombre, a diferencia del sello o el ISRC: el usuario está arreglando una etiqueta, no cambiando de grabación.

## Risks / Trade-offs

- [Un archivo con las etiquetas de otra canción da un nombre equivocado] → Si el título no se parece al nombre del archivo, manda el archivo. Si se equivocan los dos, la ruta está a la vista y se corrige a mano.
- [Otra versión de la misma canción] → La biblioteca nombra la que tiene el usuario, que puede no ser la que suena. Es el mismo tema.
- [Un proyecto con un solo autor principal] → La versión está fijada y su suma comprobada. Sin él, la aplicación vuelve a depender solo del motor.
- [En Linux, un disco conectado después de arrancar no aparece en el contenedor] → El README pide conectarlo antes o reiniciar. No se ha probado; en macOS con OrbStack, sí.
- [El contenedor ve todos los discos] → Solo lectura, sin privilegios y publicado solo en el propio equipo. `TLM_DISKS_DIR` permite limitarlo.
- [Dos horas de procesador] → `nice`, dos procesadores libres, se puede cancelar y la aplicación se usa mientras tanto.

## Migration Plan

La migración solo añade. Los análisis ya hechos no cambian hasta volver a analizarlos. Volver a la versión anterior exige restaurar la copia de la base de datos, como en los cambios previos; `data/library` se puede borrar sin perder nada que no se pueda volver a crear.
