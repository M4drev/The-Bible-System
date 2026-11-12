"""Preferência de destino; leitura compatível com o script anterior."""

import json
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "material-extraction" / "settings.json"


def load_destination(path: Path = CONFIG_PATH) -> str:
    for candidate in (path, Path.home() / ".yt_mp3_config.json"):
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
            value = data.get("destination", data.get("pasta", "")) if isinstance(data, dict) else ""
            if isinstance(value, str):
                return value
        except (OSError, ValueError):
            pass
    return ""


def save_destination(destination: str, path: Path = CONFIG_PATH) -> None:
    from .storage import write_json

    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, {"destination": destination})
