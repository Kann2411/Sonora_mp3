"""Preferencias del modo escritorio (carpeta de destino), guardadas en un JSON."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

_lock = threading.Lock()


def _settings_file() -> Path:
    base = Path(os.getenv("APPDATA") or Path.home()) / "Sonora"
    base.mkdir(parents=True, exist_ok=True)
    return base / "settings.json"


def _default_output_dir() -> Path:
    return Path.home() / "Music" / "Sonora"


def load() -> dict:
    with _lock:
        try:
            data = json.loads(_settings_file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
    data.setdefault("output_dir", str(_default_output_dir()))
    data.setdefault("bitrate", 192)
    return data


def save(**changes) -> dict:
    data = load() | changes
    with _lock:
        _settings_file().write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


def output_dir() -> Path:
    path = Path(load()["output_dir"])
    path.mkdir(parents=True, exist_ok=True)
    return path
