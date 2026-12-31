"""
Artista y título de una canción a partir de las etiquetas y del nombre de su archivo.

Ninguno de los dos basta: hay etiquetas vacías, de relleno o de otra canción, y
nombres con números de pista, referencias de discos y marcas de quien los subió.
"""

import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import PurePosixPath

from src.core.titles import normalize, split_version

# Guion entre el artista y el título. Los nombres copiados de Discogs lo llevan largo y con una
# marca invisible delante: "Lash \u200e– It's Over Now"
_SEPARATOR = re.compile(r"\s\u200e?[-–—]\s")
# Lo que puede ir delante del nombre
_PREFIX = re.compile(r"""
    \s*(?:
        [\[(][^\])]*\d[^\])]*[\])]                            # referencia del disco: "(NR012) ", "[lim_026]"
      | (?:\d{1,2}\s?-\s?)?(?:\d{1,3}|[a-d]\d{1,2})\s*[-.]    # pista: "01 - ", "1-02 - ", "03.", "B2."
      | [a-d]\.(?!\w\.)                                       # cara: "B.", pero no "D.W.X."
      | \d{2,3}(?=\s+[^\W\d])                                 # "02 Take U Back", pero no "3 Styles"
    )\s*-?\s*""", re.IGNORECASE | re.VERBOSE)
# Parte del nombre que solo es el número de pista o la cara del vinilo: "03", "b2", "(5)"
_TRACK_NUMBER = re.compile(r"\(?(?:\d{1,3}|[a-d]\d{0,2})\)?", re.IGNORECASE)
# Nombre sin espacios, como los de los discos que circulan por la red: "03-angerfist_-_187-dgn"
_PACKED_NAME = re.compile(r"(?=.*_|\d{2,3}-)\S+")
# Las siglas de quien lo subió, al final de uno de esos nombres
_UPLOADER = re.compile(r"-[a-z0-9]{2,8}$", re.IGNORECASE)

_EXTENSION = re.compile(r"\.(?:mp3|wav|flac|aiff?|m4a|ogg)$", re.IGNORECASE)
# Calidad del archivo o año, al final del título: "Chawicha -320", "Sky (WEB)", "Automatik (2008)"
_BITRATE = r"(?:320|256|192|128)\s*(?:kbps|kbs|kb)?"
_FILE_DETAIL = re.compile(
    rf"\s*(?:-\s?{_BITRATE}|[(\[]\s*(?:{_BITRATE}|(?:19|20)\d\d|wav|flac|mp3|web|vinyl|explicit)\s*[)\]])$",
    re.IGNORECASE)
# Número con el que Discogs distingue a dos artistas que se llaman igual: "DJ Alex (5)"
_NAMESAKE_NUMBER = re.compile(r"\s*\(\d{1,3}\)")

_FILLER_TITLE = re.compile(r"(?:(?:audio)?track|pista|titulo|title)\s*\d*")
_FILLER_ARTISTS = {"unknown", "unknown artist", "unknow artist", "artista desconocido", "various", "various artist",
                   "various artists", "varios artistas", "va", "artist"}
# Las etiquetas más antiguas (ID3v1) cortan los textos a 30 letras
_OLD_TAG_LENGTH = 30
# Parecido mínimo para que sea el mismo título mal escrito: "Punani" y "Punami 2006"
_SIMILAR_TITLE = 0.5


def read_song_name(file_name: str, artist: str = "", title: str = "") -> tuple[str, str]:
    """Artista y título de un archivo. El título lleva la versión, y el artista puede quedar vacío.

    Args:
        file_name: nombre del archivo, sin la carpeta.
        artist, title: sus etiquetas, vacías si no las tiene.
    """
    file_name, artist, title = (_with_usual_characters(text) for text in (file_name, artist, title))
    file_artist, file_title = _from_file_name(file_name)
    if _clean(artist) == _clean(title):
        artist = ""     # las dos etiquetas llevan el nombre entero
    artist, title = _artist(artist), _clean(_EXTENSION.sub("", title))
    was_cut = len(title) == _OLD_TAG_LENGTH
    if " - " in title:
        artist, title = _without_artist(artist, title, file_artist)
    file_title, title = _without_detail(file_title), _without_detail(title)
    if _is_filler(title) or (file_artist and _is_another_song(title, file_title, file_name)):
        # El artista de una etiqueta equivocada tampoco es de fiar
        artist, title = file_artist or artist, file_title
    elif _is_shorter(title, file_title, was_cut):
        title = file_title
    return artist or file_artist, title


def _with_usual_characters(text: str) -> str:
    # macOS puede guardar las tildes aparte de su letra
    return _SEPARATOR.sub(" - ", unicodedata.normalize("NFC", text))


def _from_file_name(file_name: str) -> tuple[str, str]:
    name = PurePosixPath(file_name).stem
    if _PACKED_NAME.fullmatch(name):
        name = _UPLOADER.sub("", name).replace("_", " ")
        if " - " not in name:
            name = name.replace("-", " - ")
    return _split(_clean(name))


def _split(name: str) -> tuple[str, str]:
    """Separa "01 - Artista - B2 - Título" en artista y título. Sin guion, todo es título."""
    prefix = _PREFIX.match(name)
    if prefix and prefix.end() < len(name):
        name = name[prefix.end():]
    first, *others = [part.strip() for part in name.split(" - ")]
    while others and (not first or _TRACK_NUMBER.fullmatch(first)):
        first, *others = others
    while len(others) > 1 and _TRACK_NUMBER.fullmatch(others[0]):
        others = others[1:]
    return (_artist(first), " - ".join(others)) if others else ("", first)


def _without_artist(artist: str, title: str, file_artist: str) -> tuple[str, str]:
    """Separa un título etiquetado como "Artista - Título" o "B2 - Título"."""
    first, rest = _split(title)
    if first and artist and normalize(first) not in (normalize(artist), normalize(file_artist)):
        return artist, title    # el guion es del título: "Fantasy Vol.5 - Heaven"
    return first or artist, rest


def _artist(text: str) -> str:
    # Una etiqueta con varios artistas los separa con punto y coma
    artist = ", ".join(_clean(name) for name in _NAMESAKE_NUMBER.sub("", text).split(";"))
    return "" if normalize(artist) in _FILLER_ARTISTS or _is_filler(artist) else artist


def _without_detail(title: str) -> str:
    return _FILE_DETAIL.sub("", title) or title


def _clean(text: str) -> str:
    return " ".join(text.split())


def _is_filler(text: str) -> bool:
    """Vacío, "Track 12" o las notas de mezcla de un DJ: "2-4t-2b-4f"."""
    name = normalize(text)
    words = re.findall(r"[^\W\d_]+", text)
    is_mixing_note = (all(len(word) <= 2 for word in words) and len(re.findall(r"\d+", text)) > 1
                      and re.search(r"[-,]", text) is not None)
    return not name or is_mixing_note or _FILLER_TITLE.fullmatch(name) is not None


def _is_another_song(title: str, file_title: str, file_name: str) -> bool:
    """Si la etiqueta no tiene nada que ver con el nombre del archivo."""
    base, file_base = (normalize(split_version(text)[0]) for text in (title, file_title))
    title, file_name = normalize(title), normalize(file_name)
    words = {word for word in title.split() if len(word) > 2}
    has_common_word = not words.isdisjoint(file_name.split())
    is_inside = title.replace(" ", "") in file_name.replace(" ", "")
    is_similar = SequenceMatcher(None, base, file_base, autojunk=False).ratio() >= _SIMILAR_TITLE
    return not (has_common_word or is_inside or is_similar)


def _is_shorter(title: str, file_title: str, was_cut: bool) -> bool:
    """Si el nombre del archivo trae el mismo título, y además la versión o el final que falta."""
    base, version = split_version(file_title)
    if version and normalize(base) == normalize(title):
        return True
    whole, start = normalize(file_title), normalize(title)
    rest = whole.removeprefix(start)
    ends_mid_word = not rest.startswith(" ")
    was_cut = was_cut or title.count("(") > title.count(")") or ends_mid_word
    return whole != start and whole.startswith(start) and was_cut
