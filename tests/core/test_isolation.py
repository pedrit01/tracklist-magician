"""El núcleo no depende del resto del proyecto ni de la red."""

import ast
from pathlib import Path

CORE = Path(__file__).parents[2] / "src" / "core"
FORBIDDEN = {"fastapi", "starlette", "uvicorn", "sqlite3", "shazamio", "yt_dlp", "aiohttp", "httpx", "requests"}


def imported_modules(source: str) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # "from src import web" importa src.web
            base = "." * node.level + (node.module or "")
            modules.update(f"{base}.{alias.name}" for alias in node.names)
    return modules


def is_allowed(module: str) -> bool:
    if module.startswith("..") or module.split(".")[0] in FORBIDDEN:
        return False
    return module.split(".")[0] != "src" or module.startswith("src.core.")


def test_core_only_imports_core():
    files = list(CORE.rglob("*.py"))
    assert files
    wrong = {f"{path.name}: {module}" for path in files
             for module in imported_modules(path.read_text(encoding="utf-8")) if not is_allowed(module)}
    assert not wrong


def test_the_check_detects_forbidden_imports():
    source = "from src import web\nimport src.engines.base\nfrom ..web import app\nimport sqlite3\nimport json"
    allowed = {module for module in imported_modules(source) if is_allowed(module)}
    assert allowed == {"json"}
