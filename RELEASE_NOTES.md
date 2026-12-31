# Tracklist Magician 0.0.1

Primera versión. Pega el enlace de una sesión de DJ de YouTube, SoundCloud o Mixcloud y obtén sus canciones, cada una con su minuto. Las busca en tu propia música y en Shazam, te deja corregir el resultado y lo exporta a Excel, CSV o texto.

## Cómo instalarla

Solo necesitas Docker, con Docker Compose 2.24 o posterior:

```bash
git clone https://github.com/pedrit01/tracklist-magician.git
cd tracklist-magician
docker compose up -d
```

Abre http://localhost:8001 y pega un enlace. Para reconocer también con tu música, sigue [estos pasos](https://github.com/pedrit01/tracklist-magician#reconocer-con-tu-música).

Sin clonar el repositorio, con la imagen publicada para arm64 y amd64:

```bash
docker run -d --name tracklist-magician --restart unless-stopped \
  -p 127.0.0.1:8001:8001 -v tlm-data:/data \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  ghcr.io/pedrit01/tracklist-magician:0.0.1
```

> No tiene login. Publica el puerto solo en `127.0.0.1`, como en los ejemplos.

## Qué incluye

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

## Resultados

Con una biblioteca de 28.912 canciones y precisión normal, comparando con el tracklist que publicó cada autor:

| sesión | tiempo | canciones encontradas | equivocadas |
| --- | --- | --- | --- |
| Cantaditas remember, 93 min | 2 min | 20 de 20 | 2 dudosas |
| Cantaditas de los 2000, 83 min | 12 min | 20 de 21 | 3 dudosas y 1 segura |
| Newstyle cantado, 68 min | 21 min | 27 de 31 | 1 dudosa |

Todas las equivocadas vienen de Shazam. La que se dio por segura era un megamix comercial, y ahora esos se descartan. Solo con Shazam, una sesión de 59 minutos tardó 42 y se encontraron sus 20 canciones, con 2 equivocadas.

## Limitaciones conocidas

- Shazam no lo reconoce todo y a veces se equivoca, sobre todo con temas inéditos, mashups y hardcore antiguo. Se usa a través de una interfaz no oficial que puede dejar de funcionar.
- Shazam admite 3 peticiones por minuto. Sin tu música, una sesión de una hora tarda unos 40 minutos con la precisión normal, y hasta cuatro veces más si apenas reconoce nada.
- AudD aparece en la lista de motores, pero todavía no se puede usar.
- Mixcloud no permite enlazar a un minuto, así que esas sesiones se abren desde el principio.
- En Linux, conecta el disco de tu música antes de arrancar la aplicación.

## Condiciones y licencias

Está pensada para uso personal. Las condiciones de las plataformas pueden no permitir la descarga del audio, ni siquiera temporal: tú decides si tu uso las cumple. [Más detalles](https://github.com/pedrit01/tracklist-magician#condiciones-de-las-plataformas).

La imagen incluye [Olaf](https://github.com/JorenSix/Olaf) 4.3.1, de Joren Six, con licencia AGPL-3.0. Se ejecuta aparte y sin modificar, y su código fuente está en [su repositorio](https://github.com/JorenSix/Olaf/tree/v4.3.1).
