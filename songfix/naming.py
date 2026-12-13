"""Build the new file name, rename the file, and keep the log."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from . import settings as cfg

UNKNOWN = "unknown"
BAD_CHARS = '<>:"/\\|?*'
MAX_LEN = 170


def sanitize(text: str, limit: int = 90) -> str:
    """Remove characters Windows does not allow in a file name."""
    cleaned = "".join(" " if ch in BAD_CHARS or ord(ch) < 32 else ch for ch in text)
    cleaned = " ".join(cleaned.split())
    cleaned = cleaned.strip(" .")
    if len(cleaned) > limit:
        cleaned = cleaned[:limit].rstrip(" .")
    return cleaned


def build_title(match: dict | None, bpm, key, quality_label: str, fallback_name: str = "") -> str:
    """[song name] - [artist] - [bpm] - [key] - [quality]"""
    if match:
        song = sanitize(match.get("title") or "", 100) or UNKNOWN
        artist = sanitize(match.get("artist") or "", 60) or UNKNOWN
    else:
        song = sanitize(fallback_name, 100) or UNKNOWN
        artist = UNKNOWN

    tempo = f"{int(bpm)}" if bpm else UNKNOWN
    musical_key = sanitize(key, 20) if key else UNKNOWN
    quality = sanitize(quality_label, 20) or UNKNOWN

    title = f"{song} - {artist} - {tempo} - {musical_key} - {quality}"
    if len(title) > MAX_LEN:
        title = title[:MAX_LEN].rstrip(" .-")
    return title


def unique_path(target: Path) -> Path:
    """Append a number when the name is already used."""
    if not target.exists():
        return target
    for counter in range(2, 500):
        candidate = target.with_name(f"{target.stem} ({counter}){target.suffix}")
        if not candidate.exists():
            return candidate
    raise OSError("Too many files with the same name.")


def rename(path, new_title: str) -> tuple[Path, Path]:
    """Rename the file next to itself. Returns (old_path, new_path)."""
    old_path = Path(path)
    if not old_path.exists():
        raise OSError("The file no longer exists.")
    target = unique_path(old_path.with_name(f"{sanitize(new_title)}{old_path.suffix}"))
    if target == old_path:
        return old_path, old_path
    old_path.rename(target)
    return old_path, target


def log_rename(entry: dict) -> dict:
    """Add one line to the log file. Returns the entry as written."""
    record = {"time": datetime.datetime.now().isoformat(timespec="seconds")}
    record.update(entry)
    with cfg.log_path().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def read_log(limit: int = 200) -> list[dict]:
    """The newest log entries first."""
    path = cfg.log_path()
    if not path.exists():
        return []
    entries = []
    for line in path.read_text("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    return list(reversed(entries))[:limit]
