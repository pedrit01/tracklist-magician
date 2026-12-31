# Registro de cambios

## Versión 0.0.1 - Primera versión (31 de diciembre de 2026)

### Análisis

- Sesiones de YouTube, SoundCloud y Mixcloud a partir de su enlace, con tres precisiones: un fragmento cada 60, 30 o 15 segundos.
- El análisis sigue aunque cierres la página, y las canciones aparecen según se reconocen. Las sesiones se analizan de una en una.
- Si el análisis falla, se cancela o la aplicación se reinicia, conservas lo encontrado y puedes continuarlo donde estaba.

### Reconocimiento

- **Con tu música**, si quieres. La aplicación crea un índice de tu carpeta, sin escribir en ella, y reconoce esas canciones aunque el DJ las acelere hasta un 20 %. También te dice en qué archivo está cada una.
- **Con Shazam**, para el resto. Los fragmentos que no reconoce se prueban también un 6 % y un 12 % más lentos, porque en hardcore y newstyle los DJ aceleran los temas.
- **Con el tracklist del autor**, si está en la descripción de la sesión. Confirma las canciones que coinciden, señala las que no están en él y propone las que faltan.

### Revisión y exportación

- Las canciones dudosas y los tramos sin reconocer se ven en el tracklist. Puedes corregir, añadir, confirmar o borrar canciones, y abrir la sesión en su minuto.
- **Historial** con el resultado de todas las sesiones, también de las que no terminaron. Se puede buscar por sesión, canal, artista o canción.
- Exportación a Excel, CSV y texto. Excel y CSV se importan en [fake-music-hunter](https://github.com/pedrit01/fake-music-hunter).

### Instalación

- Imagen de Docker para arm64 y amd64 en GitHub Container Registry. Se ejecuta sin privilegios, solo escribe en su carpeta de datos y en la temporal, y solo se puede abrir desde el propio equipo.

### Limitaciones conocidas

- Shazam no lo reconoce todo y a veces se equivoca, sobre todo con temas inéditos, mashups y hardcore antiguo. Se usa a través de una interfaz no oficial que puede dejar de funcionar.
- Shazam admite 3 peticiones por minuto. Sin tu música, una sesión de una hora tarda unos 40 minutos con la precisión normal, y hasta cuatro veces más si apenas reconoce nada.
- AudD aparece en la lista de motores, pero todavía no se puede usar.
- Mixcloud no permite enlazar a un minuto, así que esas sesiones se abren desde el principio.
- No tiene login: no la publiques en la red.
- En Linux, conecta el disco de tu música antes de arrancar la aplicación.
