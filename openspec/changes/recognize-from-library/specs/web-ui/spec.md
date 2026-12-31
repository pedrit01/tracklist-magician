# Spec Delta

## ADDED Requirements

### Requirement: Gestionar la biblioteca
La pantalla de biblioteca SHALL indicar la carpeta, las canciones indexadas, la fecha de la última actualización y los archivos que no se han indexado. SHALL permitir crear, actualizar y cancelar, y mostrar durante la actualización el progreso y el tiempo que falta. Cada situación SHALL explicar qué puede hacer el usuario.

#### Scenario: Sin configurar
- **WHEN** no hay carpeta configurada
- **THEN** se explica para qué sirve la biblioteca y qué hay que escribir en la configuración

#### Scenario: En marcha
- **WHEN** se han procesado 7.000 de 28.000 archivos en 30 minutos
- **THEN** se ve ese progreso y que faltan unos 90 minutos, y se puede cancelar

#### Scenario: Disco desconectado
- **WHEN** la carpeta configurada no está disponible
- **THEN** se indica que hay que conectar el disco para actualizar, y que lo indexado se sigue usando

#### Scenario: Actualización a medias
- **WHEN** la última actualización no terminó
- **THEN** se indica cuántas canciones faltan y se ofrece continuar

#### Scenario: Archivos ilegibles
- **WHEN** hay archivos que no se han podido leer
- **THEN** se puede ver la lista con sus rutas

### Requirement: Canciones de la biblioteca
Cada canción reconocida con la biblioteca SHALL indicar con texto que el usuario ya la tiene, y en qué archivo. Al corregir su nombre, el archivo SHALL conservarse.

#### Scenario: Canción de la biblioteca
- **WHEN** una canción se ha reconocido por el archivo "Cantaos/Sylver/07.Sylver - Forgiven.flac"
- **THEN** la fila muestra "En tu biblioteca" y esa ruta

#### Scenario: Corregir el nombre
- **WHEN** el usuario corrige el título de esa canción
- **THEN** la fila sigue indicando el archivo

### Requirement: Uso de la biblioteca en el análisis
Si hay canciones indexadas, antes de analizar SHALL indicarse que se buscará primero en la biblioteca y que el tiempo estimado es un máximo. Durante el análisis, la búsqueda en la biblioteca SHALL mostrarse como una fase con su porcentaje.

#### Scenario: Antes de analizar
- **WHEN** hay 28.000 canciones indexadas y se prepara un análisis
- **THEN** se lee que primero se buscará en ellas y que el análisis tardará como mucho el tiempo indicado

#### Scenario: Durante la búsqueda
- **WHEN** el análisis está buscando en la biblioteca
- **THEN** la fase es "Buscando en tu biblioteca", con su barra de progreso

## MODIFIED Requirements

### Requirement: Pantallas
La interfaz SHALL tener cuatro pantallas con dirección propia: inicio (`/`), con el campo de enlace y las últimas sesiones; archivo (`/sesiones`); sesión (`/sesiones/:id`), con el progreso o el tracklist; y biblioteca (`/biblioteca`).

#### Scenario: Enlace directo
- **WHEN** el usuario abre o recarga `/sesiones/12`
- **THEN** ve esa sesión

#### Scenario: Dirección inexistente
- **WHEN** abre una sesión que no existe
- **THEN** ve un mensaje con un enlace al archivo
