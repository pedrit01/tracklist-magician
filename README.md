# Tracklist Magician

Aplicación web para uso personal que obtiene el tracklist de una sesión de DJ a partir de su enlace de YouTube, SoundCloud o Mixcloud. Escucha un fragmento cada pocos segundos, busca las canciones en tu propia música y en Shazam, y te deja corregir el resultado y exportarlo a Excel, CSV o texto. Los archivos de Excel y CSV se pueden importar en [fake-music-hunter](https://github.com/pedrit01/fake-music-hunter).

## Arrancar

Solo necesitas Docker, con Docker Compose 2.24 o posterior.

```bash
git clone https://github.com/pedrit01/tracklist-magician.git
cd tracklist-magician
docker compose up -d
```

Abre http://localhost:8001. La primera vez tarda un poco más, porque descarga la imagen, de unos 330 MB.

Para pararla, `docker compose down`. Las sesiones se guardan en la carpeta `data/` y siguen ahí al volver a arrancar.

En Linux, si el contenedor no arranca y `docker compose logs` dice que no se puede escribir en la carpeta de datos, haz tuya la carpeta (`sudo chown "$(id -u):$(id -g)" data`) y pon tu usuario en la línea `user:` de `docker-compose.yml`.

## Usar

1. Pega el enlace de una sesión. Verás su título y su duración antes de empezar.
2. Elige la precisión y analiza. Las canciones van apareciendo según se reconocen. Puedes cerrar la página: el análisis sigue, y las sesiones se analizan de una en una.
3. Revisa el tracklist. Las canciones que Shazam solo ha reconocido una vez salen como dudosas, y los tramos sin reconocer también se ven. Puedes corregir, añadir, confirmar o borrar canciones, y abrir la sesión en su minuto. Mixcloud no permite enlazar a un minuto, así que ahí se abre desde el principio.
4. Copia el tracklist o expórtalo.

Si el análisis falla o lo cancelas, conservas lo que haya encontrado hasta ese momento: puedes corregirlo y exportarlo igual, y al continuarlo solo se analiza lo que falta. En **Historial** están todas las sesiones con su resultado, también las que no terminaron, y puedes buscar en ellas por sesión, canal, artista o canción.

Si el autor publica el tracklist en la descripción de la sesión, la aplicación lo compara con lo reconocido: confirma las canciones que coinciden, señala las que no están y propone como dudosas las que faltan. Si la lista no lleva minutos, el de las propuestas es aproximado. Las sesiones que ya tenías la aprovechan al volver a analizarlas.

| precisión | un fragmento cada | sesión de 1 hora, si se reconoce todo a la primera |
| --- | --- | --- |
| Rápida | 60 segundos | unos 20 minutos |
| Normal | 30 segundos | unos 40 minutos |
| Exhaustiva | 15 segundos | unos 80 minutos |

En hardcore, newstyle y otros estilos los DJ aceleran los temas, y Shazam no los reconoce así. Por eso, cuando un fragmento falla, la aplicación lo prueba también un 6 % y un 12 % más lento. Encuentra más canciones, pero tarda más: si Shazam apenas reconoce nada, hasta cuatro veces los tiempos de la tabla. Shazam limita las peticiones, y la aplicación espera cuando se lo pide.

Shazam no reconoce todo. Fallan sobre todo los temas inéditos o poco conocidos, los mashups y las introducciones, donde a veces da una canción equivocada.

### Reconocer con tu música

Es opcional. La aplicación puede crear un índice de las canciones que tienes y buscar en él antes de preguntar a Shazam. Con los temas que tienes se equivoca menos que Shazam, los reconoce aunque el DJ los acelere hasta un 20 % y te dice en qué archivo están. A Shazam solo se le pregunta por el resto, así que también tarda menos.

1. Crea un archivo `.env` junto a `docker-compose.yml` con la ruta de tu música y, si quieres, los nombres de las subcarpetas que no son canciones:

   ```bash
   TLM_MUSIC_DIR=/Volumes/MI_DISCO/Musica
   TLM_MUSIC_EXCLUDE=Samples,Loops
   ```

2. Ejecuta `docker compose up -d` y abre **Biblioteca**.
3. Pulsa **Crear el índice**. Con 30.000 canciones son unas 2 horas y media y entre 1 y 2 GB en `data/library`. Mientras tanto puedes usar la aplicación, y si lo cancelas o la reinicias, después continúa donde estaba.

Cuando añadas, cambies o borres música, pulsa **Actualizar**: solo se procesa lo que ha cambiado. Para reconocer canciones no hace falta tener el disco conectado; para actualizar, sí.

- El nombre de cada canción sale de las etiquetas del archivo, o del nombre del archivo si faltan o son de otra canción.
- No se indexan los archivos de menos de 30 segundos ni los de más de 20 minutos, que suelen ser muestras y mezclas.
- La aplicación ve todos los discos de `/Volumes`, pero solo puede leerlos. Para que vea menos, pon en `TLM_DISKS_DIR` la carpeta que quieras.
- Si tu música no está en un disco externo, pon en `TLM_DISKS_DIR` la misma ruta que en `TLM_MUSIC_DIR`.
- En Linux, pon en `TLM_DISKS_DIR` la carpeta donde se montan los discos, como `/media`. Conecta el disco antes de arrancar la aplicación, o reiníciala después.

### Llevarlo a fake-music-hunter

Exporta a Excel o CSV y sube el archivo en la pantalla de listas de fake-music-hunter para buscar las canciones en tu biblioteca. Las dos aplicaciones pueden estar en marcha a la vez.

## Configurar

No hace falta configurar nada. Para cambiar algo, crea un archivo `.env` junto a `docker-compose.yml` con las variables que quieras y ejecuta `docker compose up -d`:

```bash
TLM_MAX_DURATION_HOURS=8
```

| variable | por defecto | qué hace |
| --- | --- | --- |
| `TLM_MUSIC_DIR` | | Carpeta con tu música, para [reconocer con ella](#reconocer-con-tu-música) |
| `TLM_MUSIC_EXCLUDE` | | Nombres de las subcarpetas que no se indexan, separados por comas |
| `TLM_DISKS_DIR` | `/Volumes` | Carpeta de este equipo que la aplicación puede leer. Tiene que contener la de tu música |
| `TLM_MAX_DURATION_HOURS` | `6` | Duración máxima de una sesión |
| `TLM_SHAZAM_MIN_INTERVAL` | `20` | Segundos entre peticiones a Shazam. Admite 3 por minuto: con menos, las rechaza y no va más rápido |
| `TLM_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Nombres con los que se puede abrir la aplicación |

Si el puerto 8001 está ocupado, cambia el primer `8001` de la línea `127.0.0.1:8001:8001` de `docker-compose.yml`.

La aplicación no tiene login, así que solo se puede abrir desde el propio equipo. No la publiques en la red.

### AudD

AudD es un servicio de reconocimiento de pago. Aparece en la lista de motores, pero **esta versión todavía no puede usarlo**, aunque tengas una clave.

## Actualizar

Las plataformas cambian a menudo y las descargas pueden dejar de funcionar. Entonces la aplicación te pide que actualices. Haz antes una [copia de seguridad](#copia-de-seguridad) y ejecuta:

```bash
git pull
docker compose up -d
```

Tus sesiones y correcciones se conservan. En [CHANGELOG.md](CHANGELOG.md) está lo que cambia en cada versión.

Si no hay una versión nueva de la aplicación, puedes actualizar solo el componente de descarga: en `requirements.txt`, cambia el número de la línea de `yt-dlp` por el de su [última versión](https://pypi.org/project/yt-dlp/) y construye la imagen en tu equipo con `docker compose up -d --build`. En http://localhost:8001/api/health se ve la versión en uso.

## Copia de seguridad

Todo está en `data/`. Para la aplicación antes de copiarla, porque los últimos cambios pueden estar aún en archivos auxiliares:

```bash
docker compose down
cp -R data data-copia
docker compose up -d
```

El índice de tu música, `library`, es lo que más ocupa y se puede volver a crear: puedes borrarlo de la copia. En ese caso, al restaurarla, abre **Biblioteca** y pulsa **Continuar**.

Para restaurarla, con la aplicación parada, cambia la carpeta `data` por la copia. Para volver a una versión anterior de la aplicación necesitas también una copia hecha con ella.

## Qué se envía y a quién

- **YouTube, SoundCloud y Mixcloud** reciben la petición de la sesión, como al abrirla en el navegador. No se usan tus cuentas ni tus cookies.
- **Shazam** recibe una huella de cada fragmento, calculada en tu equipo, no el audio.
- **Las miniaturas y las carátulas** las carga tu navegador desde los servidores de cada plataforma y de Apple.

El audio se descarga en `data/tmp`, se borra al terminar el análisis y no se puede obtener desde la aplicación. Ni tus tracklists ni tu música salen de tu equipo: el índice se crea y se consulta en él.

## Condiciones de las plataformas

Las condiciones de estas plataformas pueden no permitir la descarga del audio, ni siquiera temporal, y Shazam se usa a través de una interfaz no oficial que puede dejar de funcionar. La aplicación está pensada para uso personal. No entra en contenido privado, de pago o con restricción de edad, ni intenta saltarse los límites. Tú decides si tu uso cumple las condiciones de cada servicio.

## Programas incluidos

La imagen incluye [Olaf](https://github.com/JorenSix/Olaf) 4.3.1, de Joren Six, con licencia AGPL-3.0. Es el programa que crea el índice de tu música y busca en él. La aplicación lo ejecuta aparte y sin modificarlo. Su código fuente está en [su repositorio](https://github.com/JorenSix/Olaf/tree/v4.3.1), y sus licencias, en `/usr/share/doc/olaf` dentro de la imagen.

## Desarrollo

Todo se ejecuta en Docker:

```bash
docker build -f docker/dev.Dockerfile -t tlm-dev .
docker run --rm -v "$PWD":/app tlm-dev pytest
docker run --rm -v "$PWD/frontend":/app -v tlm-node-modules:/app/node_modules -w /app node:22-alpine sh -c "npm ci && npm test"
docker/e2e.sh
```

Para usar la aplicación con el código de la carpeta, en vez de la versión publicada, ejecuta `docker compose up -d --build`. Para volver a la publicada, `docker compose pull` y `docker compose up -d`.

### Comprobación de las plataformas

Las plataformas cambian sin avisar. Esta prueba consulta una sesión pública de cada una:

```bash
docker run --rm -v "$PWD":/app tlm-dev pytest -m live tests/sources
```

Última vez que pasaron las tres: 30 de diciembre de 2026, con yt-dlp 2026.12.12.

### Compatibilidad con fake-music-hunter

Comprueba con el lector real de fake-music-hunter que entiende los archivos exportados. Necesita su repositorio al lado de este, que se monta en solo lectura:

```bash
docker run --rm -v "$PWD":/app -v tlm-compat:/out tlm-dev \
  python -m tests.compat.check_fake_music_hunter export /out
docker run --rm -v "$PWD/tests/compat":/check:ro -v "$PWD/../fake-music-hunter":/fmh:ro -v tlm-compat:/out \
  -w /fmh tlm-dev python /check/check_fake_music_hunter.py read /out
docker volume rm tlm-compat
```

### Publicar una versión

1. En una rama, cambia el número en `src/__init__.py`, `frontend/package.json`, `frontend/package-lock.json` y `docker-compose.yml`, añade la versión a `CHANGELOG.md` y reescribe `RELEASE_NOTES.md`. Una prueba comprueba que el número es el mismo en todos.
2. Fusiona la rama en `develop`, y `develop` en `main`.
3. Etiqueta `main` y publica la imagen y la versión. La imagen se construye con el código de la etiqueta en GitHub, no con el de tu carpeta. `gh` necesita el permiso `write:packages`.

   ```bash
   version=X.Y.Z
   git checkout main && git pull
   git tag -a "Version-$version" -m "Tracklist Magician $version"
   git push origin "Version-$version"

   gh auth token | docker login ghcr.io -u pedrit01 --password-stdin
   docker buildx build --push --platform linux/arm64,linux/amd64 \
     -t "ghcr.io/pedrit01/tracklist-magician:$version" \
     -t ghcr.io/pedrit01/tracklist-magician:latest \
     "https://github.com/pedrit01/tracklist-magician.git#Version-$version"

   gh release create "Version-$version" --title "Tracklist Magician $version" --notes-file RELEASE_NOTES.md
   ```

4. Avanza `develop` hasta `main`, para que también tenga la etiqueta:

   ```bash
   git checkout develop && git merge --ff-only main && git push
   ```
