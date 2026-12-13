"""Work out tempo and key from the audio itself, using ffmpeg and numpy."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 22050
MAX_SECONDS = 120

# Krumhansl-Kessler key profiles.
MAJOR = np.array(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
)
MINOR = np.array(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
)
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def ffmpeg_path() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found

    # ffmpeg that travels with the app: inside the packaged exe, next to it, or in installer/bin.
    places = []
    bundle = getattr(sys, "_MEIPASS", "")
    if bundle:
        places.append(Path(bundle))
    if getattr(sys, "frozen", False):
        places.append(Path(sys.executable).resolve().parent)
    places.append(Path(__file__).resolve().parent.parent / "installer" / "bin")
    for folder in places:
        candidate = folder / "ffmpeg.exe"
        if candidate.is_file():
            return str(candidate)

    for guess in (
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
    ):
        if os.path.exists(guess):
            return guess
    return None


def decode(path, seconds: int = MAX_SECONDS, sr: int = SR) -> np.ndarray | None:
    """Decode the first `seconds` of the file to mono float32 samples."""
    exe = ffmpeg_path()
    if exe is None:
        return None
    cmd = [
        exe,
        "-v",
        "quiet",
        "-nostdin",
        "-i",
        str(path),
        "-t",
        str(seconds),
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "-",
    ]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=180)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0 or not done.stdout:
        return None
    data = np.frombuffer(done.stdout, dtype=np.float32)
    if data.size < sr:
        return None
    return data


def estimate_bpm(y: np.ndarray, sr: int = SR, hop: int = 256) -> int | None:
    """Beat tracking by onset-strength autocorrelation."""
    if y.size < sr * 4:
        return None
    count = y.size // hop
    frames = y[: count * hop].reshape(count, hop)
    energy = np.sqrt((frames ** 2).mean(axis=1)) + 1e-9
    flux = np.diff(np.log(energy))
    flux = np.maximum(flux, 0.0)
    peak = float(flux.max())
    if peak <= 0:
        return None
    flux = flux / peak

    x = flux - flux.mean()
    ac = np.correlate(x, x, "full")[x.size - 1 :]
    if ac.size < 8 or ac[0] <= 0:
        return None
    ac = ac / ac[0]

    fps = sr / hop
    lo = max(2, int(round(fps * 60 / 200)))  # 200 BPM
    hi = min(ac.size - 2, int(round(fps * 60 / 60)))  # 60 BPM
    if hi <= lo:
        return None
    lag = lo + int(np.argmax(ac[lo : hi + 1]))

    shift = 0.0
    if 0 < lag < ac.size - 1:
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        denom = a - 2 * b + c
        if abs(denom) > 1e-12:
            shift = 0.5 * (a - c) / denom
            shift = max(-0.5, min(0.5, shift))

    bpm = 60.0 * fps / (lag + shift)
    while bpm < 70:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    return int(round(bpm))


def estimate_key(y: np.ndarray, sr: int = SR, n_fft: int = 4096, hop: int = 2048) -> str | None:
    """Average chroma, then the best correlation with major and minor profiles."""
    if y.size < n_fft:
        return None
    window = np.hanning(n_fft)
    count = 1 + (y.size - n_fft) // hop
    step = max(1, count // 400)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    band = (freqs >= 55.0) & (freqs <= 1760.0)
    if not band.any():
        return None
    sel_freqs = freqs[band]
    # A is pitch class 9 when C is 0.
    classes = (np.round(12 * np.log2(sel_freqs / 440.0)).astype(int) + 9) % 12

    chroma = np.zeros(12)
    for i in range(0, count, step):
        seg = y[i * hop : i * hop + n_fft] * window
        mag = np.abs(np.fft.rfft(seg))[band]
        np.add.at(chroma, classes, mag)

    total = chroma.sum()
    if total <= 0:
        return None
    chroma = chroma / total

    best_score = -2.0
    best_name = None
    for root in range(12):
        for profile, mode in ((MAJOR, "major"), (MINOR, "minor")):
            score = float(np.corrcoef(chroma, np.roll(profile, root))[0, 1])
            if score > best_score:
                best_score = score
                best_name = f"{NOTES[root]} {mode}"
    return best_name


def analyze(path) -> dict:
    """Return {'bpm': int|None, 'key': str|None, 'error': str}."""
    result = {"bpm": None, "key": None, "error": ""}
    if ffmpeg_path() is None:
        result["error"] = "ffmpeg was not found, so tempo and key were not calculated."
        return result
    audio = decode(path)
    if audio is None:
        result["error"] = "The audio could not be decoded, so tempo and key were not calculated."
        return result
    try:
        result["bpm"] = estimate_bpm(audio)
        result["key"] = estimate_key(audio)
    except Exception as exc:  # noqa: BLE001 - never block the window
        result["error"] = f"Tempo and key calculation failed: {exc}"
    return result
