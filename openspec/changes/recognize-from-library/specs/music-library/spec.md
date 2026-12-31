# Spec Delta

## Purpose

Mantener un índice de la música que el usuario tiene en su equipo, para reconocer con él las canciones de las sesiones y decir en qué archivo están.

## ADDED Requirements

### Requirement: Carpeta de música
El sistema SHALL buscar archivos de audio en la carpeta configurada y en sus subcarpetas, salvo las que se llamen como alguno de los nombres excluidos. MUST NOT modificar, mover ni borrar nada en ella. Sin carpeta configurada, la aplicación SHALL funcionar igual, sin biblioteca.

#### Scenario: Subcarpeta excluida
- **WHEN** la carpeta excluida es `Samples` y hay música en `Musica/Samples` y en `Musica/Packs/samples`
- **THEN** no se indexa ninguna de las dos

#### Scenario: Archivos ocultos
- **WHEN** macOS ha dejado un `._cancion.mp3` junto a `cancion.mp3`
- **THEN** solo cuenta `cancion.mp3`

#### Scenario: Sin configurar
- **WHEN** no se ha indicado ninguna carpeta
- **THEN** los análisis usan solo el motor, y pedir que se cree el índice devuelve 409 con la explicación

### Requirement: Crear el índice
El usuario SHALL poder pedir que se indexe su música. El índice SHALL quedar guardado con los datos de la aplicación, de modo que para reconocer MUST NOT hacer falta la carpeta de música. Las canciones ya indexadas SHALL usarse en los análisis aunque falten otras.

#### Scenario: Primera vez
- **WHEN** termina de indexarse la carpeta
- **THEN** se indica cuántas canciones hay y cuándo se actualizó

#### Scenario: Disco desconectado
- **WHEN** el índice está hecho y el disco de la música no está conectado
- **THEN** los análisis siguen reconociendo sus canciones

#### Scenario: Análisis durante la creación
- **WHEN** se lanza un análisis con el índice a medias
- **THEN** busca en las canciones ya indexadas, sin detener la creación

#### Scenario: Se pide dos veces
- **WHEN** se pide actualizar mientras hay una actualización en marcha
- **THEN** la respuesta es 409 y la que está en marcha continúa

### Requirement: Procesar solo lo que cambia
Al actualizar, el sistema SHALL añadir los archivos nuevos, volver a procesar los que hayan cambiado de tamaño o de fecha y quitar los que ya no estén. MUST NOT volver a procesar los demás.

#### Scenario: Nada ha cambiado
- **WHEN** se actualiza una biblioteca de 29.000 canciones sin cambios
- **THEN** termina en menos de un minuto

#### Scenario: Archivo borrado
- **WHEN** el usuario borra una canción de su carpeta y actualiza
- **THEN** los análisis siguientes ya no la encuentran, y los tracklists anteriores no cambian

#### Scenario: Carpeta no disponible
- **WHEN** se actualiza con el disco desconectado, o la carpeta no tiene música
- **THEN** no se quita ninguna canción del índice y se indica que la carpeta no está disponible

### Requirement: Continuar tras una interrupción
Cancelar la actualización, reiniciar la aplicación o desconectar el disco MUST conservar lo ya indexado. La siguiente actualización SHALL continuar con lo que faltaba.

#### Scenario: Cancelar
- **WHEN** el usuario cancela con 10.000 de 29.000 canciones indexadas
- **THEN** se detiene en 10 segundos como máximo, y al volver a pedirlo quedan 19.000

#### Scenario: Disco desconectado a mitad
- **WHEN** el disco se desconecta mientras se indexa
- **THEN** la actualización se detiene indicando la causa, y ningún archivo queda marcado como ilegible

#### Scenario: Sin espacio
- **WHEN** no queda espacio para el índice
- **THEN** la actualización se detiene indicándolo, y ningún archivo queda marcado como ilegible

#### Scenario: Índice borrado
- **WHEN** alguien borra la carpeta del índice
- **THEN** al arrancar, todas las canciones constan como pendientes

### Requirement: Archivos que no se indexan
El sistema SHALL dejar fuera los archivos de menos de 30 segundos o más de 20 minutos, que son muestras o mezclas, y los que no se puedan leer. SHALL indicar cuántos hay de cada tipo y cuáles son los ilegibles. Un archivo ilegible MUST NOT detener la actualización.

#### Scenario: Mezcla completa de un recopilatorio
- **WHEN** un disco trae además una pista de 74 minutos con todas sus canciones mezcladas
- **THEN** esa pista no se indexa y las canciones sueltas sí

#### Scenario: Archivo con defectos leves
- **WHEN** el indexador rechaza un archivo que un reproductor sí puede leer
- **THEN** se convierte antes a otro formato y se indexa

#### Scenario: Archivo dañado
- **WHEN** un archivo no tiene audio que se pueda leer
- **THEN** aparece entre los ilegibles, y no se vuelve a intentar hasta que cambie

### Requirement: Nombre de cada canción
El artista, el título y la versión SHALL salir de las etiquetas del archivo. Lo que falte en ellas o no sirva SHALL salir del nombre del archivo, sin el número de pista ni la referencia del disco. El año o el formato entre paréntesis al final del título SHALL quitarse. Si el título de la etiqueta no se parece en nada al nombre del archivo, SHALL prevalecer el nombre del archivo.

#### Scenario: Sin etiquetas
- **WHEN** "[lim_026]_prism_-_b2_-_edge_of_heaven_(regi's_instrumental_mix)-2003.mp3" no tiene etiquetas
- **THEN** es "edge of heaven", versión "regi's instrumental mix", de "prism"

#### Scenario: Guion largo
- **WHEN** "Lash – It's Over Now.mp3" no tiene etiquetas y separa el artista con un guion largo, como los nombres copiados de Discogs
- **THEN** es "It's Over Now", de "Lash"

#### Scenario: Etiquetas de relleno
- **WHEN** "107-djd-unnamed-dgn.mp3" está etiquetado como "Unknown artist - Track 7"
- **THEN** es "unnamed", de "djd"

#### Scenario: Etiqueta de otra canción
- **WHEN** "07.Sylver - Forgiven.flac" está etiquetado como "Milk Inc. - Promise (DJ Philip Mix)"
- **THEN** es "Forgiven", de "Sylver"

#### Scenario: Versión solo en el nombre
- **WHEN** "01 - Madelyne - Beautiful Child (Milk Inc. Radio mix).flac" está etiquetado como "Madelyne - Beautiful Child"
- **THEN** su versión es "Milk Inc. Radio mix"
