# Spec Delta

## Purpose

Ofrecer una interfaz web en español, clara y accesible, para enviar sesiones, seguir su análisis, corregir el tracklist y consultar el archivo.

## ADDED Requirements

### Requirement: Pantallas
La interfaz SHALL tener tres pantallas con dirección propia: inicio (`/`), con el campo de enlace y las últimas sesiones; archivo (`/sesiones`); y sesión (`/sesiones/:id`), con el progreso o el tracklist.

#### Scenario: Enlace directo
- **WHEN** el usuario abre o recarga `/sesiones/12`
- **THEN** ve esa sesión

#### Scenario: Dirección inexistente
- **WHEN** abre una sesión que no existe
- **THEN** ve un mensaje con un enlace al archivo

### Requirement: Enviar una sesión
Desde el inicio, el usuario SHALL poder pegar un enlace, ver la sesión y lanzar el análisis. Las opciones de motor y precisión SHALL tener valores por defecto, para no obligar a elegir.

#### Scenario: Camino corto
- **WHEN** el usuario pega un enlace válido
- **THEN** la vista previa aparece sin más acciones y basta con pulsar "Analizar"

#### Scenario: Duración estimada
- **WHEN** se conoce el ritmo del motor elegido
- **THEN** antes de lanzar el análisis se indica cuánto tardará aproximadamente, y durante el análisis, cuánto falta

#### Scenario: Enlace no válido
- **WHEN** el enlace no se admite
- **THEN** el motivo aparece junto al campo y el texto escrito se conserva

### Requirement: Seguir el análisis
La pantalla de sesión SHALL mostrar la fase, una barra de progreso, las canciones encontradas y el botón de cancelar. Al terminar SHALL mostrar el tracklist sin recargar. El título de la pestaña SHALL reflejar el progreso.

#### Scenario: Termina con la página abierta
- **WHEN** el análisis termina
- **THEN** el progreso deja paso al tracklist

#### Scenario: Falla
- **WHEN** el análisis falla
- **THEN** se muestra el motivo y un botón para reintentar

### Requirement: Mostrar el tracklist
La interfaz SHALL distinguir las canciones seguras, dudosas y corregidas y los tramos sin identificar con texto o icono, no solo con color. SHALL permitir ver solo lo que necesita revisión.

#### Scenario: Filtrar lo pendiente
- **WHEN** el usuario activa "Por revisar"
- **THEN** solo ve canciones dudosas y tramos sin identificar

#### Scenario: Editar en la fila
- **WHEN** el usuario edita una canción
- **THEN** los campos aparecen en su sitio, Intro guarda y Escape cancela

### Requirement: Estados vacíos, de carga y de error
Cada pantalla SHALL tener un estado de carga, uno vacío que indique qué hacer y uno de error con opción de reintentar. Si el servicio no responde, SHALL mostrarse un aviso general hasta que vuelva.

#### Scenario: Archivo vacío
- **WHEN** no hay ninguna sesión
- **THEN** se explica cómo analizar la primera, con acceso al campo de enlace

#### Scenario: Búsqueda sin resultados
- **WHEN** una búsqueda no encuentra nada
- **THEN** se indica el texto buscado y se ofrece quitar los filtros

#### Scenario: Servicio detenido
- **WHEN** el contenedor se para con la página abierta
- **THEN** aparece "Sin conexión" en menos de 20 segundos y desaparece al volver

### Requirement: Accesibilidad
La interfaz SHALL cumplir WCAG 2.2 AA: todo se puede usar con el teclado, el foco es visible, los campos tienen etiqueta y los avisos se anuncian a los lectores de pantalla.

#### Scenario: Solo teclado
- **WHEN** el usuario no usa el ratón
- **THEN** puede enviar una sesión, cancelarla, corregir una canción y exportar

#### Scenario: Progreso con lector de pantalla
- **WHEN** avanza el análisis
- **THEN** se anuncian los cambios de fase y el final, no cada fragmento

### Requirement: Diseño adaptable y tema
La interfaz SHALL ser usable desde 360 píxeles de ancho sin desplazamiento horizontal y seguir el tema claro u oscuro del sistema.

#### Scenario: Pantalla estrecha
- **WHEN** se abre un tracklist a 360 píxeles de ancho
- **THEN** se leen minuto, artista y título, y las acciones siguen disponibles

### Requirement: Idioma e identidad propia
Todos los textos SHALL estar en español, con fechas y números en formato de España. La interfaz MUST NOT usar el nombre, el logotipo, los textos ni el diseño visual de TrackId.net.

#### Scenario: Formatos
- **WHEN** se muestra un coste de 0,6 dólares
- **THEN** se lee `0,60 $`

#### Scenario: Marca
- **WHEN** se revisa la interfaz
- **THEN** solo aparece la marca Tracklist Magician
