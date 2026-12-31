# Tasks

## 1. Reglas, sin audio

- [x] 1.1 Leer artista, título y versión de las etiquetas y del nombre del archivo en `core/file_names.py`; verificar con los nombres reales difíciles de la biblioteca y los escenarios de la especificación
- [x] 1.2 Aceptar y repartir las coincidencias en `core/library_runs.py`; verificar cada escenario, y con las respuestas reales guardadas que sigue dando 491 fragmentos y ninguna canción equivocada
- [x] 1.3 Llevar la comparación de canciones a `core/song_names.py` y usarla al unir detecciones de la biblioteca y del motor, y al compararlas con la lista del autor; verificar los escenarios y que lo que ya se reconocía no cambia

## 2. Índice

- [x] 2.1 Instalar Olaf en las dos imágenes con un único script que comprueba la suma; verificar que se ejecuta sin privilegios, que están sus licencias, y que con otra suma la imagen no se construye
- [x] 2.2 Añadir, quitar y consultar con Olaf en `src/library/olaf.py`; verificar con el programa real y canciones generadas que reconoce un trozo acelerado, y que distingue un archivo ilegible de un fallo del índice
- [x] 2.3 Recorrer la carpeta, leer etiquetas y convertir archivos en `src/library/files.py`; verificar con archivos ocultos, excluidos, dañados, muy cortos y muy largos

## 3. Servicio

- [x] 3.1 Añadir la configuración y la migración; verificar que una base de datos anterior se actualiza sin perder datos y que una ruta relativa se rechaza al arrancar
- [x] 3.2 Crear, actualizar, cancelar y continuar en `src/web/library.py`; verificar cada escenario de la especificación, incluidos el disco desconectado a mitad y el disco lleno
- [x] 3.3 Añadir las rutas de `/api/library` y `library_path`; verificar los errores, corregir, restaurar y volver a analizar
- [x] 3.4 Buscar en la biblioteca en las dos pasadas del análisis; verificar qué fragmentos recibe el motor, el reintento, la cancelación y que un fallo de la biblioteca no detiene el análisis

## 4. Interfaz

- [x] 4.1 Crear la pantalla de biblioteca con todas sus situaciones; verificar en el navegador, con axe, en claro y oscuro y a 360 píxeles
- [x] 4.2 Mostrar la biblioteca en la preparación del análisis, en el progreso y en cada canción; verificar en el navegador

## 5. Despliegue

- [x] 5.1 Montar los discos en `docker-compose.yml`; verificar en la imagen de producción que son de solo lectura, que arranca sin el disco y que lo ve al conectarlo
- [x] 5.2 Explicar en el README la biblioteca, la configuración, las copias de seguridad y la licencia, y actualizar CLAUDE.md; verificar que los comandos funcionan tal como están escritos

## 6. Comprobación real

- [x] 6.1 Medir la regla con un índice de miles de canciones más; anotar en `design.md` si aparecen canciones equivocadas
- [x] 6.2 Indexar música real y analizar con la aplicación sesiones con tracklist conocido; anotar aciertos, errores, peticiones y tiempo

## Workflow follow-up

- Archivar este cambio después de `add-dj-set-tracklists`, `recognize-sped-up-songs` y `use-published-tracklist`, porque modifica sus requisitos.
