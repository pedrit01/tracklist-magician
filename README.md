# Tracklist Magician

Aplicación web para uso personal que obtiene el tracklist de una sesión de DJ a partir de su enlace de YouTube, SoundCloud o Mixcloud. Está en desarrollo: la API ya analiza, corrige, busca y exporta sesiones, pero todavía no hay interfaz.

## Comprobación de las plataformas

Las plataformas cambian sin avisar. Esta prueba consulta una sesión pública de cada una:

```bash
docker run --rm -v "$PWD":/app tlm-dev pytest -m live tests/sources
```

Última vez que pasaron las tres: 30 de diciembre de 2026, con yt-dlp 2026.12.12.

## Compatibilidad con fake-music-hunter

Comprueba con el lector real de fake-music-hunter que entiende los archivos exportados. Necesita su repositorio al lado de este, que se monta en solo lectura:

```bash
docker run --rm -v "$PWD":/app -v tlm-compat:/out tlm-dev \
  python -m tests.compat.check_fake_music_hunter export /out
docker run --rm -v "$PWD/tests/compat":/check:ro -v "$PWD/../fake-music-hunter":/fmh:ro -v tlm-compat:/out \
  -w /fmh tlm-dev python /check/check_fake_music_hunter.py read /out
docker volume rm tlm-compat
```
