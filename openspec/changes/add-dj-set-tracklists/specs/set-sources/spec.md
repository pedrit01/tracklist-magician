# Spec Delta

## Purpose

Definir qué enlaces de sesiones se admiten, qué datos se obtienen de ellos y cómo se trata el audio descargado, que solo existe mientras dura el análisis.

## ADDED Requirements

### Requirement: Plataformas admitidas
El sistema SHALL aceptar enlaces `http` y `https` a una sesión concreta de YouTube, SoundCloud o Mixcloud, incluidos sus dominios móviles y cortos. Cualquier otro enlace MUST rechazarse sin hacer ninguna petición de red a su servidor.

#### Scenario: Enlace de cada plataforma
- **WHEN** el usuario envía `https://www.youtube.com/watch?v=ID`, `https://youtu.be/ID`, `https://soundcloud.com/canal/sesion`, `https://on.soundcloud.com/abc` o `https://www.mixcloud.com/canal/sesion/`
- **THEN** el enlace se acepta y se identifica su plataforma

#### Scenario: Otro dominio
- **WHEN** el usuario envía `https://ejemplo.com/sesion.mp3` o `http://192.168.1.1/`
- **THEN** la respuesta es 422, indica las plataformas admitidas y no se contacta con ese servidor

#### Scenario: Dominio que imita a uno admitido
- **WHEN** el usuario envía `https://youtube.com.ejemplo.com/watch?v=ID`
- **THEN** el enlace se rechaza como dominio no admitido

#### Scenario: Enlace corto que lleva fuera
- **WHEN** un enlace corto admitido redirige a un dominio que no lo está
- **THEN** la sesión se rechaza y no se descarga nada

### Requirement: Una sesión por enlace
Cada enlace SHALL corresponder a una sola sesión. Los enlaces a canales, perfiles o listas de reproducción MUST rechazarse, y los parámetros de lista de un enlace a un vídeo SHALL ignorarse.

#### Scenario: Vídeo dentro de una lista
- **WHEN** el usuario envía `https://www.youtube.com/watch?v=ID&list=LISTA&index=4`
- **THEN** solo se analiza el vídeo `ID`

#### Scenario: Canal completo
- **WHEN** el usuario envía el enlace a un perfil de SoundCloud
- **THEN** se rechaza con un mensaje que pide el enlace de una sesión concreta

### Requirement: Vista previa de la sesión
Antes de analizar, el sistema SHALL mostrar el título, el canal, la duración, la plataforma y la miniatura de la sesión si existe, sin descargar el audio.

#### Scenario: Sesión disponible
- **WHEN** el usuario comprueba un enlace válido
- **THEN** ve los datos de la sesión y puede elegir las opciones y lanzar el análisis

#### Scenario: Plataforma que no responde
- **WHEN** la plataforma no responde en 30 segundos
- **THEN** se informa de que no se ha podido consultar la sesión y se puede volver a intentar

### Requirement: Sesiones no analizables
El sistema SHALL rechazar las sesiones privadas, borradas, de pago, protegidas, con restricción de edad o de región, los directos en curso y las que duren más del máximo configurado (6 horas por defecto). El mensaje MUST indicar el motivo. El sistema MUST NOT intentar esquivar estas restricciones.

#### Scenario: Directo en curso
- **WHEN** el enlace es de una emisión que no ha terminado
- **THEN** se rechaza y se indica que se podrá analizar cuando termine

#### Scenario: Demasiado larga
- **WHEN** la sesión dura 7 horas y el máximo es 6
- **THEN** se rechaza indicando ambas duraciones

#### Scenario: Requiere iniciar sesión
- **WHEN** la plataforma pide una cuenta para reproducir la sesión
- **THEN** se rechaza indicándolo y no se piden credenciales al usuario

### Requirement: Detectar audio incompleto
Tras la descarga, el sistema SHALL comparar la duración del audio con la anunciada. Si el audio dura menos del 95 % de lo anunciado, el análisis MUST fallar con un mensaje que lo explique.

#### Scenario: Solo se obtiene un avance
- **WHEN** una pista de SoundCloud anuncia 90 minutos pero solo se descargan 30 segundos
- **THEN** el análisis falla, indica que la plataforma solo ofrece un avance y no se crea un tracklist parcial

### Requirement: Sesión ya analizada
El sistema SHALL reconocer la misma sesión aunque el enlace esté escrito de otra forma, a partir de la plataforma y de su identificador. MUST NOT crear una segunda copia.

#### Scenario: Mismo vídeo con otro enlace
- **WHEN** existe una sesión de `youtube.com/watch?v=ID` y el usuario envía `youtu.be/ID?t=120`
- **THEN** se le lleva a la sesión existente, donde puede volver a analizarla

#### Scenario: Sesión en curso
- **WHEN** el usuario envía un enlace que ya está en cola o analizándose
- **THEN** se muestra ese análisis y no se crea otro

### Requirement: Audio temporal
El audio descargado SHALL usarse solo para el análisis y borrarse cuando este termine, falle o se cancele. La aplicación MUST NOT ofrecer su descarga ni su reproducción.

#### Scenario: Análisis terminado
- **WHEN** un análisis acaba, sea cual sea el resultado
- **THEN** no queda ningún archivo de audio de esa sesión en el almacenamiento

#### Scenario: Cierre inesperado
- **WHEN** el servicio se detiene durante una descarga y vuelve a arrancar
- **THEN** los archivos temporales que quedaron se borran durante el arranque

#### Scenario: Sin espacio en disco
- **WHEN** no hay espacio suficiente para la descarga
- **THEN** el análisis falla indicándolo y se borra lo descargado
