# Spec Delta

## Purpose

Mostrar el resultado de una sesión como una lista ordenada y permitir que el usuario la corrija, porque ningún motor acierta siempre.

## ADDED Requirements

### Requirement: Contenido del tracklist
El tracklist SHALL listar por orden de minuto las canciones y los tramos sin identificar. Cada canción SHALL tener minuto, artista, título, versión si existe, confianza y si se ha corregido a mano; y, cuando el motor los ofrezca, sello, ISRC, carátula y enlace.

#### Scenario: Datos opcionales ausentes
- **WHEN** el motor no devuelve sello ni ISRC
- **THEN** la canción se muestra sin esos datos y sin textos como "null"

#### Scenario: Versión dentro del título
- **WHEN** el motor devuelve el título "Heroes (DJ Juanma Remix)"
- **THEN** el título es "Heroes" y la versión "DJ Juanma Remix"

#### Scenario: Paréntesis que no es una versión
- **WHEN** el título es "Raise Cain (Masters of Hardcore Anthem 2007)"
- **THEN** el título se conserva completo y no hay versión

### Requirement: Resumen de la sesión
El tracklist SHALL mostrar el título, el canal, la plataforma, la duración, la fecha del análisis, el motor, la precisión, el número de canciones y el porcentaje de la sesión identificado.

#### Scenario: Porcentaje identificado
- **WHEN** una sesión de 60 minutos tiene 15 minutos en tramos sin identificar
- **THEN** el resumen indica un 75 % identificado

### Requirement: Abrir la sesión en su minuto
Cada entrada SHALL enlazar con la sesión original en ese minuto cuando la plataforma lo permita. Si no lo permite, SHALL enlazar con la sesión.

#### Scenario: YouTube y SoundCloud
- **WHEN** el usuario abre una canción del minuto 04:30
- **THEN** la sesión se abre en otra pestaña a partir de 04:30

#### Scenario: Mixcloud
- **WHEN** la sesión es de Mixcloud
- **THEN** se abre desde el principio y la interfaz no promete el minuto

### Requirement: Editar una canción
El usuario SHALL poder cambiar el artista, el título, la versión y el minuto de una canción. El título MUST NOT quedar vacío y el minuto MUST estar dentro de la sesión.

#### Scenario: Corregir el título
- **WHEN** el usuario cambia el título y guarda
- **THEN** la canción muestra el nuevo título y queda marcada como corregida

#### Scenario: Cambiar el minuto
- **WHEN** el usuario cambia el minuto de 10:00 a 08:30
- **THEN** la lista se reordena

#### Scenario: Datos no válidos
- **WHEN** el título está vacío o el minuto supera la duración de la sesión
- **THEN** no se guarda y se indica el campo con el error

### Requirement: Confirmar una canción dudosa
El usuario SHALL poder confirmar una canción `doubtful` sin cambiar sus datos. Una canción confirmada SHALL contar como segura.

#### Scenario: Confirmar
- **WHEN** el usuario confirma una canción dudosa
- **THEN** deja de mostrarse como dudosa y se exporta como segura

### Requirement: Añadir e identificar canciones
El usuario SHALL poder añadir una canción en cualquier minuto e identificar un tramo sin identificar escribiendo sus datos.

#### Scenario: Identificar un tramo
- **WHEN** el usuario escribe artista y título en un tramo sin identificar
- **THEN** el tramo pasa a ser una canción con su mismo minuto, marcada como corregida

#### Scenario: Añadir en medio
- **WHEN** el usuario añade una canción en 12:00
- **THEN** aparece en el lugar que le corresponde por su minuto

### Requirement: Quitar y restaurar
El usuario SHALL poder quitar una canción y restaurar una canción detectada a sus datos originales. Los datos del motor MUST conservarse aunque se corrijan.

#### Scenario: Restaurar una corrección
- **WHEN** el usuario restaura una canción que había corregido
- **THEN** recupera los datos, el minuto y la confianza del motor

#### Scenario: Deshacer un borrado
- **WHEN** el usuario quita una canción y pulsa "Deshacer"
- **THEN** la canción vuelve a su sitio

### Requirement: Correcciones solo con el análisis terminado
El tracklist MUST NOT poder modificarse mientras la sesión tenga un análisis en cola o en curso.

#### Scenario: Editar durante un reanálisis
- **WHEN** se intenta editar una canción de una sesión que se está reanalizando
- **THEN** la respuesta es 409 y la interfaz explica que hay que esperar o cancelar
