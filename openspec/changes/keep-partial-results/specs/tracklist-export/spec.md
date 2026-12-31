# Spec Delta

## MODIFIED Requirements

### Requirement: Formatos de exportación
El usuario SHALL poder descargar el tracklist de una sesión, completo o incompleto, en CSV, XLSX y texto. El nombre del archivo SHALL derivarse del título de la sesión y ser válido en macOS y Windows.

#### Scenario: Título con caracteres no válidos
- **WHEN** la sesión se titula `Angerfist @ Defqon.1: 2019/2020?`
- **THEN** el archivo se descarga con un nombre sin `:`, `/` ni `?`

#### Scenario: Análisis parado
- **WHEN** se exporta una sesión cuyo análisis falló con 6 canciones reconocidas
- **THEN** el archivo contiene esas 6 canciones

#### Scenario: Sesión sin tracklist
- **WHEN** se pide exportar una sesión que no tiene tracklist
- **THEN** la respuesta es 409 e indica el motivo
