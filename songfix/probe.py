"""Read bitrate, format and duration, and decide if the file is high or low quality."""

from __future__ import annotations

from pathlib import Path

from mutagen import File as MutagenFile

# Class names mutagen uses for formats that keep every sample.
LOSSLESS = {"FLAC", "ALAC", "WAVE", "AIFF", "MonkeysAudio", "WavPack", "TrueAudio"}

FORMAT_NAMES = {
    "MP3": "MP3",
    "MP4": "M4A/AAC",
    "FLAC": "FLAC",
    "ALAC": "ALAC",
    "OGGVORBIS": "OGG Vorbis",
    "OGGOPUS": "Opus",
    "WAVE": "WAV",
    "AIFF": "AIFF",
    "WMA": "WMA",
}


def probe(path) -> dict:
    """Return a dict of facts about one audio file. Never raises."""
    path = Path(path)
    info = {
        "path": str(path),
        "name": path.name,
        "ext": path.suffix.lower(),
        "format": path.suffix.lstrip(".").upper() or "?",
        "bitrate_kbps": 0,
        "sample_rate": 0,
        "channels": 0,
        "seconds": 0.0,
        "bits": 0,
        "lossless": False,
        "error": "",
    }
    try:
        audio = MutagenFile(str(path))
    except Exception as exc:  # noqa: BLE001 - the window shows the reason
        info["error"] = f"Cannot read this file: {exc}"
        return info
    if audio is None or getattr(audio, "info", None) is None:
        info["error"] = "This is not an audio file SongFix can read."
        return info

    raw = audio.info
    kind = type(audio).__name__
    info["format"] = FORMAT_NAMES.get(kind.upper(), kind)
    info["lossless"] = kind in LOSSLESS
    info["bitrate_kbps"] = int(round(getattr(raw, "bitrate", 0) / 1000))
    info["sample_rate"] = int(getattr(raw, "sample_rate", 0) or 0)
    info["channels"] = int(getattr(raw, "channels", 0) or 0)
    info["seconds"] = float(getattr(raw, "length", 0) or 0)
    info["bits"] = int(getattr(raw, "bits_per_sample", 0) or 0)
    if not info["bitrate_kbps"] and info["seconds"] > 0:
        size = path.stat().st_size
        info["bitrate_kbps"] = int(round(size * 8 / info["seconds"] / 1000))
    return info


def _duration(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def _channels(count: int) -> str:
    if count == 1:
        return "mono"
    if count == 2:
        return "stereo"
    return f"{count} channels" if count else ""


def quality(info: dict, threshold_kbps: int) -> dict:
    """Compare the bitrate with the user limit and build the one-line summary."""
    if info.get("error"):
        return {"high": False, "label": "unknown", "summary": info["error"], "text": ""}

    lossless = bool(info["lossless"])
    kbps = info["bitrate_kbps"]
    high = lossless or kbps >= int(threshold_kbps)

    if lossless:
        label = info["format"] if info["format"] != "M4A/AAC" else "ALAC"
    else:
        label = f"{kbps}kbps" if kbps else "unknown"

    parts = [info["format"]]
    if kbps:
        parts.append(f"{kbps} kbps")
    if info["sample_rate"]:
        hz = info["sample_rate"] / 1000
        parts.append(f"{hz:.1f} kHz" if hz % 1 else f"{int(hz)} kHz")
    channels = _channels(info["channels"])
    if channels:
        parts.append(channels)
    if info["bits"]:
        parts.append(f"{info['bits']}-bit")
    if info["seconds"]:
        parts.append(_duration(info["seconds"]))

    if high and not lossless:
        summary = " · ".join(parts) + f" · at or above your {int(threshold_kbps)} kbps limit"
    elif high:
        summary = " · ".join(parts) + " · lossless, always high quality"
    else:
        summary = " · ".join(parts) + f" · below your {int(threshold_kbps)} kbps limit"

    return {
        "high": high,
        "label": label,
        "summary": summary,
        "text": "High quality!" if high else "Low quality",
    }
