# Design

## Context

La motivación está en `proposal.md`. Lo que ya existe y condiciona el diseño:

- Cada fragmento respondido se guarda en `clips` al momento. El tracklist (`entries`) solo se forma al terminar bien.
- `sets.active_job_id` indica de qué análisis sale el tracklist que se muestra. Corregir, exportar, buscar y listar dependen de que tenga valor.
- Con la biblioteca, las canciones no llegan en orden: primero todas las que tiene el usuario, repartidas por la sesión, y después las del motor, de principio a fin. "Analizado hasta el minuto X" no siempre describe lo que hay.

## Goals / Non-Goals

**Goals:**

- Que nunca se pierda de vista algo ya reconocido, pare como pare el análisis.
- Que un tracklist incompleto funcione igual que uno completo, sin casos aparte en cada pantalla.

**Non-Goals:**

- Conservar las correcciones al continuar. Habría que casar las del usuario con lo que diga el motor después; se avisa, como al volver a analizar.
- Continuar solo tras un límite del motor.

## Decisions

### 1. Guardar el tracklist mientras avanza, no al parar
Tras la búsqueda en la biblioteca y tras cada fragmento, `JobManager` forma el tracklist con lo respondido y `Store.save_progress` lo guarda como el de la sesión. Así el fallo, la cancelación y el cierre de la aplicación no necesitan nada especial: lo encontrado ya está en su sitio. Además la página puede enseñarlo en directo. Son unas 60 filas cada varios segundos.

*Alternativas:* formarlo al parar obliga a repetirlo en tres sitios, y tras un corte de luz habría que hacerlo al arrancar. Calcularlo al consultarlo no permite corregirlo ni buscar por sus canciones.

### 2. Qué tracklist se queda
`active_job_id` pasa a poder señalar un análisis sin terminar. `save_progress` guarda solo si:

- la sesión no tiene tracklist, o es del mismo análisis; o
- es de otro que tampoco terminó, y el nuevo lleva hecha al menos la misma parte.

Un tracklist completo solo lo sustituye otro completo. Si no hay nada nuevo, no se toca: un reintento que falla al empezar no borra las correcciones. Para saberlo se comparan los datos originales que guarda cada entrada.

Al empezar un análisis nuevo se borran los fallidos anteriores, excepto el que da el tracklist.

### 3. La parte analizada sale del análisis; los tramos, de los fragmentos
El porcentaje es el de fragmentos hechos sobre el total, el mismo de la barra de progreso. No puede salir de los tramos, porque las canciones propuestas por el autor los tapan.

`entries.analyzed` separa los tramos sin analizar de los que no se reconocieron. Se obtiene de las posiciones respondidas: si entre una y la siguiente hay más de un intervalo, lo de en medio no se ha preguntado. Vale también para un análisis completo en el que falló una racha de fragmentos.

*Alternativa:* un tipo de entrada nuevo. La tabla tiene una lista cerrada de tipos, y SQLite obliga a rehacerla para cambiarla.

### 4. En directo, con los avisos que ya hay
El servidor ya avisa de cada fragmento. La página vuelve a pedir la sesión cuando cambia el número de fragmentos hechos. Como cada vez se reescriben las entradas y cambia su número, mientras no se puede corregir las filas se identifican por su minuto y su título: así no se pierden ni el foco ni las carátulas.

### 5. "Historial"
El listado ya tenía todas las sesiones, pero se llamaba "Sesiones" y de las fallidas solo decía eso. Cambian el nombre y lo que cuenta de cada una; la dirección sigue siendo `/sesiones`.

## Risks / Trade-offs

- [Una canción que suena en el momento de parar solo tiene un fragmento y sale dudosa] → Es lo correcto con lo que se sabe. Al continuar se corrige sola.
- [Se exporta un tracklist incompleto sin querer] → La sesión lo indica arriba, y el tramo sin analizar está en la lista.
- [El autor publica la lista con minutos y el análisis se para pronto] → Casi todo serán propuestas. Van señaladas, y es más útil que nada.

## Migration Plan

La migración solo añade una columna. Los análisis fallidos antes de este cambio enseñan su resultado al continuarlos. Volver a la versión anterior exige restaurar la copia de la base de datos.
