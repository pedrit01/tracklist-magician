# Spec Delta

## MODIFIED Requirements

### Requirement: Pantallas
La interfaz SHALL tener cuatro pantallas con dirección propia: inicio (`/`), con el campo de enlace y las últimas sesiones; historial (`/sesiones`), con todas las sesiones y su resultado; sesión (`/sesiones/:id`), con el progreso y el tracklist; y biblioteca (`/biblioteca`).

#### Scenario: Enlace directo
- **WHEN** el usuario abre o recarga `/sesiones/12`
- **THEN** ve esa sesión

#### Scenario: Dirección inexistente
- **WHEN** abre una sesión que no existe
- **THEN** ve un mensaje con un enlace al historial

### Requirement: Seguir el análisis
La pantalla de sesión SHALL mostrar la fase, una barra de progreso, las canciones encontradas y el botón de cancelar. Las canciones SHALL aparecer en el tracklist según se reconocen, sin recargar. El título de la pestaña SHALL reflejar el progreso.

#### Scenario: Durante el análisis
- **WHEN** se reconoce una canción con la página abierta
- **THEN** aparece en el tracklist, que no se puede corregir hasta que el análisis acabe

#### Scenario: Termina con la página abierta
- **WHEN** el análisis termina
- **THEN** el progreso desaparece y queda el tracklist

#### Scenario: Falla
- **WHEN** el análisis falla
- **THEN** se muestra el motivo y un botón para continuarlo o reintentarlo

#### Scenario: Falla con canciones reconocidas
- **WHEN** el análisis falla o se cancela al 58 %
- **THEN** se indica qué parte se ha analizado y debajo está el tracklist de lo encontrado, que se puede corregir, copiar y exportar

### Requirement: Mostrar el tracklist
La interfaz SHALL distinguir las canciones seguras, dudosas y corregidas, los tramos sin identificar y los tramos sin analizar con texto o icono, no solo con color. SHALL permitir ver solo lo que necesita revisión.

#### Scenario: Filtrar lo pendiente
- **WHEN** el usuario activa "Por revisar"
- **THEN** solo ve canciones dudosas y tramos sin identificar, no los que faltan por analizar

#### Scenario: Editar en la fila
- **WHEN** el usuario edita una canción
- **THEN** los campos aparecen en su sitio, Intro guarda y Escape cancela
