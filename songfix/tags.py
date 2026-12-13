"""Read and write ID3 tags, and the equivalent tags on other formats."""

from __future__ import annotations

from pathlib import Path

from mutagen import File as MutagenFile
from mutagen.flac import FLAC
from mutagen.id3 import ID3, ID3NoHeaderError, TBPM, TCON, TDRC, TIT2, TKEY, TPE1, TALB
from mutagen.mp4 import MP4

VORBIS = ("FLAC", "OggVorbis", "OggOpus")


def read_text_tags(path) -> dict:
    """Title, artist and friends from the existing tags. Empty dict when there are none."""
    out: dict[str, str] = {}
    try:
        audio = MutagenFile(str(path), easy=True)
    except Exception:  # noqa: BLE001
        return out
    if audio is None or not getattr(audio, "tags", None):
        return out
    for key, name in (
        ("title", "title"),
        ("artist", "artist"),
        ("album", "album"),
        ("date", "year"),
        ("genre", "genre"),
    ):
        value = audio.tags.get(key)
        if value:
            text = str(value[0]).strip()
            if text:
                out[name] = text
    return out


def read_bpm_key(path) -> tuple[int | None, str | None]:
    """BPM and key already stored in the file."""
    bpm: int | None = None
    key: str | None = None
    try:
        audio = MutagenFile(str(path))
    except Exception:  # noqa: BLE001
        return None, None
    if audio is None:
        return None, None
    kind = type(audio).__name__
    try:
        if kind in ("MP3", "WAVE", "AIFF") and audio.tags is not None:
            raw_bpm = audio.tags.get("TBPM")
            raw_key = audio.tags.get("TKEY")
            if raw_bpm is not None:
                bpm = int(str(raw_bpm).split("/")[0])
            if raw_key is not None:
                key = str(raw_key)
        elif kind in VORBIS:
            if audio.get("bpm"):
                bpm = int(str(audio["bpm"][0]).split("/")[0])
            if audio.get("key"):
                key = str(audio["key"][0])
        elif kind == "MP4":
            if audio.get("tmpo"):
                bpm = int(audio["tmpo"][0])
            freeform = audio.get("----:com.apple.iTunes:KEY")
            if freeform:
                key = freeform[0].decode("utf-8", "ignore")
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        pass
    return bpm, key


def write_tags(path, meta: dict) -> str:
    """Write title/artist/album/year/bpm/key. Returns a short note for the window."""
    path = Path(path)
    try:
        audio = MutagenFile(str(path))
    except Exception as exc:  # noqa: BLE001
        return f"No tags were written: {exc}"
    if audio is None:
        return "No tags were written: this format is not supported."

    kind = type(audio).__name__
    title = str(meta.get("title") or "").strip()
    artist = str(meta.get("artist") or "").strip()
    album = str(meta.get("album") or "").strip()
    year = str(meta.get("year") or "").strip()
    bpm = meta.get("bpm")
    key = str(meta.get("key") or "").strip()

    try:
        if kind in ("MP3", "WAVE", "AIFF"):
            try:
                tags = ID3(str(path))
            except ID3NoHeaderError:
                tags = ID3()
            if title:
                tags.setall("TIT2", [TIT2(encoding=3, text=title)])
            if artist:
                tags.setall("TPE1", [TPE1(encoding=3, text=artist)])
            if album:
                tags.setall("TALB", [TALB(encoding=3, text=album)])
            if year:
                tags.setall("TDRC", [TDRC(encoding=3, text=year)])
            if bpm:
                tags.setall("TBPM", [TBPM(encoding=3, text=str(int(bpm)))])
            if key:
                tags.setall("TKEY", [TKEY(encoding=3, text=key)])
            tags.save(str(path), v2_version=3)

        elif kind == "FLAC":
            flac = FLAC(str(path))
            _set_vorbis(flac, title, artist, album, year, bpm, key)
            flac.save()

        elif kind in ("OggVorbis", "OggOpus"):
            _set_vorbis(audio, title, artist, album, year, bpm, key)
            audio.save()

        elif kind == "MP4":
            if title:
                audio["\xa9nam"] = [title]
            if artist:
                audio["\xa9ART"] = [artist]
            if album:
                audio["\xa9alb"] = [album]
            if year:
                audio["\xa9day"] = [year]
            if bpm:
                audio["tmpo"] = [int(bpm)]
            if key:
                audio["----:com.apple.iTunes:KEY"] = [key.encode("utf-8")]
            audio.save()

        else:
            return f"Tags were not written: {kind} is not supported."
    except Exception as exc:  # noqa: BLE001
        return f"Tags were not written: {exc}"
    return "Tags written."


def _set_vorbis(audio, title, artist, album, year, bpm, key) -> None:
    if title:
        audio["title"] = [title]
    if artist:
        audio["artist"] = [artist]
    if album:
        audio["album"] = [album]
    if year:
        audio["date"] = [year]
    if bpm:
        audio["bpm"] = [str(int(bpm))]
    if key:
        audio["key"] = [key]
