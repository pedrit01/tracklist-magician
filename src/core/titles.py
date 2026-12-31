"""
Títulos de canciones: separar la versión y normalizar textos para comparar y buscar.
"""

import re
import unicodedata

# Palabras que convierten un paréntesis en una versión de la canción
_VERSION_WORDS = {
    "remix", "mix", "edit", "bootleg", "vip", "dub", "rework", "refix", "remake", "version",
    "remaster", "remastered", "extended", "instrumental", "acapella", "reprise", "mashup", "flip",
}

# Marca que ponen las tiendas a las pistas de un disco mezclado: es la misma grabación
_MIXED_MARK = "mixed"

# Palabras de los nombres de sesiones y mezclas, que los motores a veces dan en lugar de una canción
_DJ_SET = re.compile(r"\b(?:sesion|b2b|dj set|liveset|podcast|megamix)\b")

# Último grupo entre paréntesis o corchetes: "Heroes (DJ Juanma Remix)"
_TRAILING_GROUP = re.compile(r"\s*(?:\(([^()]*)\)|\[([^\[\]]*)\])\s*$")

# Lo que separa a varios artistas
_ARTIST_SEPARATORS = re.compile(r"[,;&/]|\b(?:and|feat|ft|featuring|vs|versus|presents|pres|with|x)\b", re.IGNORECASE)

# Se quitan sin dejar espacio: "Don't" → "dont"
_APOSTROPHES = re.compile(r"[’'´`‘]")
# Todo lo que no es letra ni número, en cualquier alfabeto
_SYMBOLS = re.compile(r"[\W_]+")
# Letras que Unicode no descompone en una letra básica y un signo
_SPECIAL_LETTERS = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ð": "d", "æ": "ae", "œ": "oe", "ı": "i"})


def normalize(text: str) -> str:
    """Minúsculas, sin tildes ni signos, con un espacio entre palabras.

    "Canción Mágica!" → "cancion magica". `&` se escribe `and` y `rmx`, `remix`.
    """
    lowered = _APOSTROPHES.sub("", text.casefold()).translate(_SPECIAL_LETTERS)
    decomposed = unicodedata.normalize("NFKD", lowered)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    words = _SYMBOLS.sub(" ", without_accents.replace("&", " and ")).split()
    return " ".join("remix" if word == "rmx" else word for word in words)


def split_version(title: str) -> tuple[str, str]:
    """Separa del título las versiones que lleva al final.

    "Heroes (DJ Juanma Remix)" → ("Heroes", "DJ Juanma Remix"). Un paréntesis
    que no es una versión se queda en el título: "Raise Cain (Anthem 2007)".
    La marca "[Mixed]" se descarta.
    """
    remaining = title.strip()
    versions: list[str] = []
    while match := _TRAILING_GROUP.search(remaining):
        text = (match.group(1) or match.group(2) or "").strip()
        # Un título que es solo un paréntesis no puede quedarse vacío
        is_mark = normalize(text) == _MIXED_MARK
        if match.start() == 0 or not (is_mark or _is_version(text)):
            break
        if not is_mark:
            versions.insert(0, text)
        remaining = remaining[:match.start()]
    return remaining, " ".join(versions)


def song_key(artist: str, title: str, version: str) -> tuple[str, str, str]:
    """Clave para saber si dos textos nombran la misma canción."""
    return _comparable(artist), _comparable(title), _comparable(version)


def artist_names(artist: str) -> frozenset[str]:
    """Cada artista por separado, normalizado: "Fred again.. & Delilah" → {"fred again", "delilah"}."""
    names = (normalize(name) for name in _ARTIST_SEPARATORS.split(artist))
    return frozenset(name for name in names if name)


def is_dj_set(artist: str, title: str) -> bool:
    """Si la respuesta de un motor nombra una sesión de otro DJ o una mezcla de varias canciones.

    "B-GORMOR - B-GORMOR SET VULKAN" lo es; "Robyn - Set Me Free", no.
    """
    artist, title = normalize(artist), normalize(title)
    is_named_after_artist = bool(artist) and f"{title} ".startswith(f"{artist} set ")
    return is_named_after_artist or _DJ_SET.search(f"{artist} | {title}") is not None


def _is_version(text: str) -> bool:
    return not _VERSION_WORDS.isdisjoint(normalize(text).split())


def _comparable(text: str) -> str:
    # Un título hecho solo de signos ("???") se compara tal cual: normalizado
    # quedaría vacío y sería igual que cualquier otro
    return normalize(text) or text.strip()
