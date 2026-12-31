# Spec Delta

## ADDED Requirements

### Requirement: Acceso a la música
El despliegue SHALL dar al contenedor acceso a los discos del equipo en solo lectura. La aplicación MUST arrancar aunque el disco de la música no esté conectado y, en macOS, SHALL verlo al conectarlo, sin reiniciar.

#### Scenario: Solo lectura
- **WHEN** un proceso del contenedor intenta escribir en la carpeta de música
- **THEN** el sistema lo impide

#### Scenario: Arranque sin el disco
- **WHEN** se arranca con el disco desconectado y se conecta después
- **THEN** la aplicación funciona desde el principio, y la carpeta pasa a estar disponible

### Requirement: Programas incluidos en la imagen
Los programas que no vienen de los repositorios de la distribución SHALL tener la versión fijada. Al construir la imagen SHALL comprobarse su suma SHA-256, y si no coincide la construcción MUST fallar. La imagen SHALL incluir sus licencias.

#### Scenario: Descarga alterada
- **WHEN** el archivo descargado no tiene la suma esperada
- **THEN** la imagen no se construye
