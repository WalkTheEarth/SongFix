"""Make a small test file: a 120 BPM click track that plays a C major chord."""

from __future__ import annotations

import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
DURATION = 24
BPM = 120


def build(duration: int = DURATION, bpm: int = BPM, sr: int = SR) -> np.ndarray:
    t = np.arange(int(sr * duration)) / sr
    chord = (
        np.sin(2 * np.pi * 261.63 * t)
        + np.sin(2 * np.pi * 329.63 * t)
        + np.sin(2 * np.pi * 392.00 * t)
    )
    chord *= 0.5 + 0.5 * np.cos(2 * np.pi * (bpm / 60.0) * t)

    clicks = np.zeros_like(t)
    period = 60.0 / bpm
    length = int(0.015 * sr)
    decay = np.exp(-np.linspace(0.0, 7.0, length))
    for beat in range(int(duration / period)):
        start = int(beat * period * sr)
        if start + length <= clicks.size:
            clicks[start : start + length] += decay

    chord = chord / (np.max(np.abs(chord)) or 1.0)
    signal = 0.45 * chord + 0.35 * clicks
    peak = np.max(np.abs(signal)) or 1.0
    return (0.85 * signal / peak).astype(np.float32)


def write_wav(path, samples: np.ndarray, sr: int = SR) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def to_mp3(wav_path, mp3_path, kbps: int = 128) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "quiet", "-y", "-i", str(wav_path), "-b:a", f"{kbps}k", str(mp3_path)],
        check=True,
    )


def make(out_dir) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    samples = build()
    wav = out / "Tone test.wav"
    write_wav(wav, samples)
    low = out / "track02.mp3"
    to_mp3(wav, low, 128)
    high = out / "track02 high.mp3"
    to_mp3(wav, high, 320)
    return {"wav": wav, "low": low, "high": high}


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "test-audio"
    for name, path in make(target).items():
        print(f"{name}: {path}")
