# Spec Delta

## ADDED Requirements

### Requirement: Imagen publicada
Cada versión SHALL publicarse en GitHub Container Registry para `linux/arm64` y `linux/amd64`, con su número y como `latest`. La imagen MUST construirse con el código etiquetado en el repositorio, sin archivos locales.

#### Scenario: Primer arranque
- **WHEN** el usuario ejecuta `docker compose up -d` y el equipo no tiene la imagen
- **THEN** se descarga la de la versión de su copia del repositorio, sin construirla

#### Scenario: La imagen no se puede descargar
- **WHEN** el registro no responde o el usuario no tiene acceso
- **THEN** la imagen se construye en el equipo y la aplicación arranca

#### Scenario: Versión nueva
- **WHEN** el usuario actualiza su copia del repositorio y vuelve a ejecutar `docker compose up -d`
- **THEN** arranca la versión nueva, con las sesiones, las correcciones y el índice de su música

### Requirement: Número de versión
El número de versión SHALL ser el mismo en `/api/health`, en la imagen que usa el despliegue, en el registro de cambios y en las notas de la versión.

#### Scenario: Se olvida cambiarlo en un archivo
- **WHEN** uno de ellos lleva otro número
- **THEN** las pruebas fallan e indican cuál

## MODIFIED Requirements

### Requirement: Programas incluidos en la imagen
Los programas que no vienen de los repositorios de la distribución SHALL tener la versión fijada. Al construir la imagen SHALL comprobarse su suma SHA-256, y si no coincide la construcción MUST fallar. La imagen SHALL incluir sus licencias y la dirección del código fuente de esa misma versión.

#### Scenario: Descarga alterada
- **WHEN** el archivo descargado no tiene la suma esperada
- **THEN** la imagen no se construye

#### Scenario: Código fuente
- **WHEN** alguien recibe la imagen publicada
- **THEN** encuentra en ella la licencia de cada programa y dónde está su código
