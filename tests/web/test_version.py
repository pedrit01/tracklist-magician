import json
import re
from pathlib import Path

from src import __version__

ROOT = Path(__file__).resolve().parents[2]


def number_in(name: str, pattern: str) -> str:
    """Primer número de versión que aparece en el archivo."""
    return re.search(pattern, (ROOT / name).read_text(encoding="utf-8"), re.MULTILINE)[1]


def test_the_version_is_the_same_everywhere():
    """Al publicar hay que cambiarla en varios archivos y es fácil olvidar uno."""
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text(encoding="utf-8"))
    found = {
        "docker-compose.yml": number_in("docker-compose.yml", r"image: ghcr\.io/pedrit01/tracklist-magician:(\S+)$"),
        "CHANGELOG.md": number_in("CHANGELOG.md", r"^## Versión (\S+)"),
        "RELEASE_NOTES.md": number_in("RELEASE_NOTES.md", r"^# Tracklist Magician (\S+)$"),
        "frontend/package.json": number_in("frontend/package.json", r'^  "version": "(.+)"'),
        "frontend/package-lock.json": lock["version"],
        "frontend/package-lock.json, packages": lock["packages"][""]["version"],
    }
    assert found == dict.fromkeys(found, __version__)
