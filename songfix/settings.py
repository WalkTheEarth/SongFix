"""Settings and file paths. Everything lives in %APPDATA%\\SongFix."""

from __future__ import annotations

import json
import os
from pathlib import Path

APP_NAME = "SongFix"

# File types that can hold audio.
AUDIO_EXTS = (
    ".mp3",
    ".m4a",
    ".m4b",
    ".aac",
    ".flac",
    ".alac",
    ".ogg",
    ".opus",
    ".wav",
    ".aiff",
    ".aif",
    ".wma",
)

DEFAULTS = {
    # Files below this bitrate are "low quality". Lossless files are always high.
    "threshold_kbps": 320,
    # Free key from https://acoustid.org/new-api-key - empty means "skip the fingerprint".
    "acoustid_key": "",
    # How sure a text match must be before we accept it (0..1).
    "match_threshold": 0.76,
    # Write ID3 (or equivalent) tags when the file is renamed.
    "write_tags": True,
}


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return app_dir() / "settings.json"


def log_path() -> Path:
    return app_dir() / "rename-log.txt"


def load() -> dict:
    data = dict(DEFAULTS)
    try:
        saved = json.loads(settings_path().read_text("utf-8"))
    except (OSError, ValueError):
        return data
    if isinstance(saved, dict):
        data.update(saved)
    return data


def save(data: dict) -> None:
    merged = dict(DEFAULTS)
    merged.update({k: v for k, v in data.items() if k in DEFAULTS})
    settings_path().write_text(json.dumps(merged, indent=2), "utf-8")
