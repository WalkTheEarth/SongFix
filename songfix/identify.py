"""Find the real song with music ID services.

Order:
  1. tags already in the file
  2. AcoustID fingerprint (needs a free key and fpcalc)
  3. Shazam (only when the optional shazamio package is installed)
  4. MusicBrainz text search on the cleaned file name
"""

from __future__ import annotations

import difflib
import json
import re
import shutil
import subprocess
from pathlib import Path

import requests

USER_AGENT = "SongFix/0.1 (https://github.com/; audio file renamer)"
TIMEOUT = 15
PLACEHOLDER = re.compile(
    r"^(track|audio|song|file|music|untitled|unknown|new|rec|recording|cd|rip|output|"
    r"download|temp|test)\s*\d*$",
    re.IGNORECASE,
)
NOISE = re.compile(
    r"\b(official|video|audio|lyrics?|hq|hd|4k|mv|m/?v|remaster(ed)?|explicit|"
    r"free\s?download|download|full\s?song|prod\.?|by)\b",
    re.IGNORECASE,
)


def clean_query(path) -> str:
    """Turn '07 - Some_Song (Official Video).mp3' into 'Some Song'."""
    stem = Path(path).stem
    text = stem.replace("_", " ").replace(".", " ")
    text = re.sub(r"^\s*\d{1,3}\s*[-–—.\s]\s*", " ", text)
    text = re.sub(r"[\[(].*?[\])]", " ", text)
    text = NOISE.sub(" ", text)
    text = re.sub(r"[-–—]+", " ", text)
    return " ".join(text.split()).strip()


def looks_like_placeholder(query: str) -> bool:
    """True for names like 'track02' or 'audio 1' that cannot identify a song."""
    text = (query or "").strip()
    if len(re.sub(r"[^A-Za-z]", "", text)) < 3:
        return True
    return bool(PLACEHOLDER.match(text))


def _ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()


def search_musicbrainz(query: str, limit: int = 5) -> dict | None:
    """Text search. Returns the best candidate dict or None."""
    if not query:
        return None
    url = "https://musicbrainz.org/ws/2/recording"
    params = {"query": query, "fmt": "json", "limit": limit}
    try:
        reply = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        reply.raise_for_status()
        data = reply.json()
    except (requests.RequestException, ValueError):
        return None

    best = None
    best_confidence = 0.0
    for recording in data.get("recordings", []) or []:
        title = recording.get("title") or ""
        credits = recording.get("artist-credit") or []
        artist = credits[0].get("name") if credits and isinstance(credits[0], dict) else ""
        album = year = ""
        releases = recording.get("releases") or []
        if releases:
            album = releases[0].get("title") or ""
            date = releases[0].get("date") or ""
            year = date[:4]
        score = float(recording.get("score") or 0) / 100.0
        text_score = max(
            _ratio(query, f"{title} {artist}"),
            _ratio(query, title),
            _ratio(query, artist),
        )
        confidence = 0.5 * text_score + 0.5 * score
        if confidence > best_confidence:
            best_confidence = confidence
            best = {
                "title": title,
                "artist": artist,
                "album": album,
                "year": year,
                "source": "MusicBrainz",
                "confidence": round(confidence, 2),
            }
    if best is None:
        return None
    best["confidence"] = best_confidence
    return best


def _fpcalc() -> str | None:
    return shutil.which("fpcalc") or shutil.which("fpcalc.exe")


def lookup_acoustid(path, api_key: str) -> dict | None:
    """Fingerprint lookup. Needs the free AcoustID key and the fpcalc tool."""
    if not api_key or _fpcalc() is None:
        return None
    try:
        done = subprocess.run(
            [_fpcalc(), "-json", str(path)], capture_output=True, timeout=120, text=True
        )
        if done.returncode != 0 or not done.stdout:
            return None
        fingerprint = json.loads(done.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    duration = int(round(float(fingerprint.get("duration") or 0)))
    fp = fingerprint.get("fingerprint")
    if not fp or duration <= 0:
        return None
    try:
        reply = requests.post(
            "https://api.acoustid.org/v2/lookup",
            data={
                "client": api_key,
                "meta": "recordings",
                "duration": duration,
                "fingerprint": fp,
            },
            timeout=TIMEOUT,
        )
        reply.raise_for_status()
        data = reply.json()
    except (requests.RequestException, ValueError):
        return None

    for result in data.get("results", []) or []:
        for recording in result.get("recordings", []) or []:
            title = recording.get("title") or ""
            artists = recording.get("artists") or []
            artist = artists[0].get("name") if artists else ""
            if title:
                return {
                    "title": title,
                    "artist": artist or "",
                    "album": "",
                    "year": "",
                    "source": "AcoustID fingerprint",
                    "confidence": 0.99,
                }
    return None


def lookup_shazam(path) -> dict | None:
    """Shazam, only when the optional shazamio package is installed."""
    try:
        from shazamio import Shazam
    except Exception:  # noqa: BLE001 - optional package
        return None
    try:
        import asyncio

        data = asyncio.run(Shazam().recognize(str(path)))
    except Exception:  # noqa: BLE001 - network or decode problem
        return None
    track = (data or {}).get("track") or {}
    title = track.get("title") or ""
    if not title:
        return None
    return {
        "title": title,
        "artist": track.get("subtitle") or "",
        "album": "",
        "year": "",
        "source": "Shazam",
        "confidence": 0.98,
    }


def identify(path, settings: dict, existing_tags: dict | None = None) -> dict | None:
    """The best match we can find, or None."""
    existing = existing_tags or {}
    title = (existing.get("title") or "").strip()
    if title and len(title) > 2:
        return {
            "title": title,
            "artist": existing.get("artist") or "",
            "album": existing.get("album") or "",
            "year": existing.get("year") or "",
            "source": "tags already in the file",
            "confidence": 1.0,
        }

    found = lookup_acoustid(path, settings.get("acoustid_key") or "")
    if found:
        return found

    found = lookup_shazam(path)
    if found:
        return found

    query = clean_query(path)
    if looks_like_placeholder(query):
        return None
    candidate = search_musicbrainz(query)
    if candidate is None:
        return None
    if candidate["confidence"] < float(settings.get("match_threshold", 0.76)):
        return None
    return candidate
