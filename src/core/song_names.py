"""
Comparación de canciones escritas de formas distintas: con erratas, otra versión u otros artistas.
"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from src.core.titles import artist_names, normalize, split_version

# Parecido mínimo entre dos títulos: "Jum-Rat" y "Jump rat"
SIMILAR_TITLE = 0.8

# En el hardcore se escriben así: "Put Da Needle On Da Record", "Tha Playah"
_THE = re.compile(r"\b(da|tha)\b")
_PARENTHESES = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")


@dataclass(frozen=True)
class SongName:
    """Artistas y título de una canción, preparados para comparar."""

    artists: frozenset[str]
    titles: frozenset[str]      # sin la versión, con y sin lo que lleva entre paréntesis

    @classmethod
    def of(cls, artist: str, title: str) -> "SongName":
        base = split_version(title)[0]
        titles = {_squash(base), _squash(_PARENTHESES.sub(" ", title))}
        artists = {_squash(name.removeprefix("dj ")) for name in artist_names(artist)}
        return cls(frozenset(artists - {""}), frozenset(titles - {""}))

    def has_same_title(self, other: "SongName") -> bool:
        return not self.titles.isdisjoint(other.titles)

    def has_similar_title(self, other: "SongName") -> bool:
        return self.has_same_title(other) or any(
            SequenceMatcher(None, mine, theirs, autojunk=False).ratio() >= SIMILAR_TITLE
            for mine in self.titles for theirs in other.titles)

    def is_by_same_artist(self, other: "SongName") -> bool:
        return not self.artists.isdisjoint(other.artists)

    def is_same_song(self, other: "SongName") -> bool:
        """Mismo artista y un título igual o casi igual."""
        return self.is_by_same_artist(other) and self.has_similar_title(other)


def _squash(text: str) -> str:
    return _THE.sub("the", normalize(text)).replace(" ", "")
