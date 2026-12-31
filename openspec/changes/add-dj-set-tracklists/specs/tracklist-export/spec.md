# Spec Delta

## Purpose

Sacar el tracklist de la aplicación en formatos útiles, sobre todo para que fake-music-hunter localice las canciones en la biblioteca y prepare la playlist de Traktor.

## ADDED Requirements

### Requirement: Formatos de exportación
El usuario SHALL poder descargar el tracklist de una sesión terminada en CSV, XLSX y texto. El nombre del archivo SHALL derivarse del título de la sesión y ser válido en macOS y Windows.

#### Scenario: Título con caracteres no válidos
- **WHEN** la sesión se titula `Angerfist @ Defqon.1: 2019/2020?`
- **THEN** el archivo se descarga con un nombre sin `:`, `/` ni `?`

#### Scenario: Sesión sin terminar
- **WHEN** se pide exportar una sesión que no tiene tracklist
- **THEN** la respuesta es 409 e indica el motivo

### Requirement: Columnas para fake-music-hunter
El CSV y el XLSX SHALL tener las columnas `N.º`, `Artista`, `Título`, `Versión`, `Minuto`, `Confianza`, `Sello`, `ISRC`, `Sesión` y `Enlace`, en ese orden. fake-music-hunter MUST detectar las de artista, título y versión sin que el usuario las asigne.

#### Scenario: Importar sin ajustes
- **WHEN** el usuario sube el archivo a fake-music-hunter
- **THEN** la vista previa asigna artista, título y versión, y contiene tantas canciones como filas exportadas

#### Scenario: Nombre de la lista
- **WHEN** se importa el XLSX de una sesión titulada "Thunderdome 2019"
- **THEN** la lista de fake-music-hunter se llama "Thunderdome 2019"

#### Scenario: Título que contiene una barra
- **WHEN** la sesión se titula "Angerfist / Defqon 2019"
- **THEN** el nombre de la lista conserva las dos partes

### Requirement: Compatibilidad con hojas de cálculo
El CSV SHALL usar `;` como separador y UTF-8 con BOM, para que Excel en español lo abra bien. Los valores que una hoja de cálculo interpretaría como fórmula MUST exportarse como texto.

#### Scenario: Tildes en Excel
- **WHEN** se abre en Excel un CSV con "Canción Mágica"
- **THEN** las columnas y las tildes son correctas

#### Scenario: Título que parece una fórmula
- **WHEN** una canción se titula `=1+1`
- **THEN** la celda muestra `=1+1` como texto y no se calcula

### Requirement: Canciones que se exportan
El CSV y el XLSX SHALL incluir las canciones y omitir los tramos sin identificar. El usuario SHALL poder excluir las dudosas. Una canción repetida en la sesión SHALL aparecer tantas veces como suene.

#### Scenario: Solo seguras
- **WHEN** un tracklist tiene 20 canciones seguras, 5 dudosas y 3 tramos, y el usuario excluye las dudosas
- **THEN** el archivo tiene 20 filas de canciones

#### Scenario: Correcciones
- **WHEN** el usuario ha corregido o confirmado canciones
- **THEN** el archivo contiene los datos corregidos y las cuenta como seguras

#### Scenario: Ninguna canción
- **WHEN** no queda ninguna canción que exportar
- **THEN** la respuesta es 409 y la interfaz lo explica en lugar de descargar un archivo vacío

### Requirement: Tracklist en texto
El usuario SHALL poder descargar y copiar el tracklist como texto, con una línea `minuto Artista - Título (Versión)` por entrada. Los tramos sin identificar SHALL aparecer como `ID - ID`.

#### Scenario: Copiar
- **WHEN** el usuario pulsa "Copiar tracklist"
- **THEN** el portapapeles contiene líneas como `04:30 Bossma 7 - Heroes (DJ Juanma Remix)` y se confirma la copia

#### Scenario: Sesión de más de una hora
- **WHEN** una canción empieza a la hora y dos minutos
- **THEN** su línea comienza por `1:02:00`
