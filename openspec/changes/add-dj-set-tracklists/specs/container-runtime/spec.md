# Spec Delta

## Purpose

Ejecutar toda la aplicación en Docker, sin instalar nada en el equipo, con los datos a salvo entre actualizaciones y sin exponerla a la red.

## ADDED Requirements

### Requirement: Arranque con un solo comando
La aplicación SHALL arrancar con `docker compose up -d` en un equipo que solo tenga Docker y funcionar sin configuración previa.

#### Scenario: Primer arranque
- **WHEN** el usuario ejecuta el comando en una copia limpia del repositorio
- **THEN** la web responde en `http://localhost:8001` y se puede analizar una sesión con Shazam

#### Scenario: Convivencia con fake-music-hunter
- **WHEN** fake-music-hunter está en marcha en el puerto 8000
- **THEN** las dos aplicaciones funcionan a la vez

### Requirement: Arquitecturas
La imagen SHALL construirse para `linux/arm64` y `linux/amd64`.

#### Scenario: Mac con Apple Silicon
- **WHEN** se construye en un Mac con Apple Silicon
- **THEN** la imagen es nativa `arm64`, sin emulación

### Requirement: Datos persistentes
La base de datos SHALL guardarse en `/data`, montado desde el equipo. Los datos MUST conservarse al reconstruir la imagen, y los cambios de esquema SHALL aplicarse solos al arrancar.

#### Scenario: Actualización
- **WHEN** se reconstruye la imagen y se vuelve a arrancar
- **THEN** las sesiones y las correcciones siguen ahí

#### Scenario: Carpeta sin permisos
- **WHEN** `/data` no se puede escribir
- **THEN** el contenedor no arranca y el registro indica la causa

### Requirement: Solo accesible desde el equipo
El despliegue de ejemplo SHALL publicar el puerto solo en `127.0.0.1`. El servicio MUST rechazar las peticiones cuyo `Host` no esté permitido y las que modifiquen datos desde otro origen.

#### Scenario: Otro equipo de la red
- **WHEN** otro equipo intenta abrir la aplicación
- **THEN** no puede conectar

#### Scenario: Otra página del navegador
- **WHEN** una web ajena intenta lanzar o borrar un análisis desde el navegador del usuario
- **THEN** la petición se rechaza con 403 y no cambia nada

### Requirement: Sin privilegios
El servicio SHALL ejecutarse con un usuario sin privilegios y escribir solo en `/data` y en su carpeta temporal.

#### Scenario: Usuario del proceso
- **WHEN** se consulta el usuario dentro del contenedor
- **THEN** no es `root`

### Requirement: Configuración por entorno
La configuración SHALL leerse de variables `TLM_*` con valores por defecto documentados. Un valor no válido MUST impedir el arranque con un mensaje que indique la variable.

#### Scenario: Valor no válido
- **WHEN** `TLM_MAX_DURATION_HOURS` vale `abc`
- **THEN** el contenedor no arranca e indica esa variable

### Requirement: Protección de la clave de AudD
La clave SHALL leerse del entorno. MUST NOT aparecer en la API, la interfaz, los mensajes de error, los registros ni la imagen.

#### Scenario: Error del motor
- **WHEN** una petición a AudD falla
- **THEN** ni el mensaje al usuario ni el registro contienen la clave

### Requirement: Comprobación de estado
El servicio SHALL ofrecer `/api/health`, que Docker usará para saber si funciona. La respuesta SHALL incluir la versión de la aplicación y la del componente de descarga.

#### Scenario: Servicio sano
- **WHEN** el servicio está listo
- **THEN** `/api/health` responde 200 y Docker lo marca como `healthy`

### Requirement: Descargas desactualizadas
Cuando una descarga falle porque la plataforma ha cambiado, el mensaje SHALL indicar que hay que actualizar la aplicación, y la documentación SHALL explicar cómo hacerlo sin perder datos.

#### Scenario: La plataforma cambia
- **WHEN** el componente de descarga ya no entiende la página de una plataforma
- **THEN** el análisis falla con un mensaje que propone actualizar y enlaza con las instrucciones
