# Mapa de reconocimiento: TrackId.net (web)

Alcance: enviar el enlace de una sesión, reconocer sus canciones y consultar el tracklist en un archivo propio.
Para: uso personal en un Mac, sin cuentas ni pagos.
Fecha: 2026-12-30

## Límites de este reconocimiento

`trackid.net` responde a los accesos automatizados con un control de Cloudflare. No se ha intentado esquivar, así que **ninguna pantalla se ha observado directamente** y REA no ha podido inspeccionar la web. Todo sale de extractos de buscadores y de páginas de terceros. No se ha leído código ni API privada de TrackId.net, y no se han encontrado sus condiciones de uso.

Confianza: **alta** (lo dice el propio sitio en un extracto indexado), **media** (lo dice un tercero), **supuesto** (deducción nuestra).

## Fuentes

| # | fuente | URL | notas |
| --- | --- | --- | --- |
| 1 | Extractos indexados del sitio | https://trackid.net/audiostreams | solicitudes, planes y estado de cada sesión |
| 2 | Páginas de sesión indexadas | https://trackid.net/audiostreams/dim317-cap | confirma la ruta `/audiostreams/<slug>` |
| 3 | Páginas de canción indexadas | https://trackid.net/musictracks/payfone-confession-of-a-queen | confirma la ruta `/musictracks/<slug>` |
| 4 | Comparativa de WhatsTheID | https://whatstheid.com/compare/trackid-net | **competidor**: tomar con cautela |
| 5 | Integración de Ora DJ | https://www.ora-dj.com/feature/trackid-integration | socio; describe datos y búsqueda del catálogo |
| 6 | Ayuda de MixesDB | https://www.mixesdb.com/w/Help:Tracklist_Generation_Tools | wiki independiente, abril de 2025 |

## Bucle principal

Pegar el enlace de una sesión y recibir, un rato después, la lista de canciones con el minuto de cada una.

## Pantallas

| ID | pantalla | ruta | propósito | componentes | confianza |
| --- | --- | --- | --- | --- | --- |
| S01 | Portada | `/` | presentar el servicio | buscador, últimas sesiones | supuesto |
| S02 | Archivo de sesiones | `/audiostreams` | buscar tracklists | búsqueda, lista | alta (existe), media (búsqueda por artista, evento o canal y filtro de género, vistos en Ora DJ) |
| S03 | Sesión | `/audiostreams/<slug>` | ver tracklist, estado y metadatos | cabecera, filas con minuto, tramos sin ID | alta (existe y muestra estado), media (contenido de las filas) |
| S04 | Canción | `/musictracks/<slug>` | ficha de una canción | datos, sesiones donde suena | alta (existe), supuesto (contenido) |
| S05 | Solicitudes | sección Requests | enviar un enlace | campo de enlace, cola | alta (existe, solo Premium) |
| S06 | Playlists | desconocida | guardar y compartir canciones | listas | alta (el sitio las menciona), supuesto (forma) |
| S07 | Cuenta y Premium | desconocida | suscripción | planes | alta (existe) |

Los estados vacío, de carga y de error no se han podido observar: los de nuestra aplicación son diseño propio.

## Flujos

```
F01 Conseguir el tracklist de una sesión
    S05 pegar enlace -> cola -> S03 tracklist listo
    clics en nuestra versión: 1 (pegar y "Analizar")
    espera en el original: "unas horas" (sitio); "2-3 horas" (competidor)
    casos límite: enlace no admitido, sesión ya analizada, audio no disponible, cola atascada

F02 Buscar una sesión ya analizada
    S02 -> S03
    casos límite: sin resultados

F03 Consultar una canción
    S03 -> S04                      fuera de la primera versión
```

## Componentes

| componente | variantes | estados | usado en |
| --- | --- | --- | --- |
| Campo de enlace | único | vacío, válido, no admitido, duplicado, enviando | S05 |
| Fila de canción | detectada, dudosa, corregida, sin identificar | normal, edición | S03 |
| Estado de sesión | en cola, descargando, reconociendo, lista, fallida, cancelada | — | S02, S03 |
| Progreso | barra con fase y porcentaje | activo, terminado | S03 |
| Tarjeta de sesión | con y sin miniatura | normal, foco | S02 |

## Modelo de datos deducido

```
AudioStream  título, canal, plataforma, enlace, estado, duración, solicitud
             evidencia: fuentes 1 y 5      confianza: media
MusicTrack   artista, título, slug
             evidencia: fuente 3           confianza: alta
Detection    sesión, canción, minuto, identificada o no
             evidencia: fuente 5           confianza: media
Playlist     nombre, canciones             confianza: supuesto
User         cuenta, plan                  confianza: media
```

AudioStream 1-n Detection, MusicTrack 1-n Detection, User 1-n Playlist.

## Matriz de funciones

Ver `features.csv`.

## Lo que no se puede o no se debe clonar

- Su archivo de sesiones ya analizadas y la comunidad que lo alimenta: son suyos. El nuestro empieza vacío.
- Su marca, textos, logotipo y diseño visual.
- Su motor de reconocimiento, que no es público. Usamos Shazam (API no oficial) o AudD (API oficial).
- Ningún motor reconoce lo que no está publicado: temas inéditos, dubplates y muchos mashups quedarán sin identificar, también en el original según la fuente 4.

## Tamaño

Primera versión: 3 pantallas, 2 flujos y 4 entidades. Partes difíciles: descargas que se rompen cuando cambian las plataformas, límites de una API no oficial y unir detecciones ruidosas en un tracklist limpio. Tamaño: **M**.
