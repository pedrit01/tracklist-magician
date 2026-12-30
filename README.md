# Tracklist Magician

Aplicación web para uso personal que obtiene el tracklist de una sesión de DJ a partir de su enlace de YouTube, SoundCloud o Mixcloud. Está en desarrollo: todavía no se puede analizar una sesión completa.

## Comprobación de las plataformas

Las plataformas cambian sin avisar. Esta prueba consulta una sesión pública de cada una:

```bash
docker run --rm -v "$PWD":/app tlm-dev pytest -m live tests/sources
```

Última vez que pasaron las tres: 30 de diciembre de 2026, con yt-dlp 2026.12.12.
