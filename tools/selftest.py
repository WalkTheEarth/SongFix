"""Check the main parts of SongFix without opening the window."""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import make_test_audio  # noqa: E402
from songfix import analysis, contextmenu, identify, naming, probe, tags  # noqa: E402

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{detail}]" if detail else ""))
    if not ok:
        failures.append(name)


def main() -> int:
    check("ffmpeg is available", analysis.ffmpeg_path() is not None, str(analysis.ffmpeg_path()))

    work = Path(tempfile.mkdtemp(prefix="songfix-test-"))
    files = make_test_audio.make(work / "audio")

    info = probe.probe(files["low"])
    check("bitrate is read", info["bitrate_kbps"] > 0, f'{info["bitrate_kbps"]} kbps')
    check("duration is read", 20 < info["seconds"] < 30, f'{info["seconds"]:.1f} s')

    low = probe.quality(info, 320)
    check("128 kbps file is low quality", not low["high"], low["summary"])
    check("quality label for a lossy file", low["label"].endswith("kbps"), low["label"])

    high = probe.quality(probe.probe(files["high"]), 320)
    check("320 kbps file is high quality", high["high"], high["summary"])

    wav_quality = probe.quality(probe.probe(files["wav"]), 320)
    check("wav is treated as lossless and high", wav_quality["high"], wav_quality["label"])

    result = analysis.analyze(str(files["low"]))
    bpm_ok = result["bpm"] is not None and abs(result["bpm"] - 120) <= 4
    check("tempo is near 120 BPM", bpm_ok, f'{result["bpm"]}')
    check("key is C major", result["key"] == "C major", str(result["key"]))

    # Rename, tags and the log.
    rename_dir = work / "rename"
    rename_dir.mkdir(parents=True)
    target = rename_dir / "track02.mp3"
    shutil.copy(files["low"], target)

    title = naming.build_title(
        {"title": "Test Song", "artist": "Test Artist"}, result["bpm"], result["key"], low["label"]
    )
    check(
        "name has the five parts",
        title.count(" - ") == 4 and title.startswith("Test Song - Test Artist - "),
        title,
    )

    old_path, new_path = naming.rename(target, title)
    check("file is renamed", new_path.exists() and old_path != new_path, new_path.name)

    note = tags.write_tags(
        new_path,
        {
            "title": "Test Song",
            "artist": "Test Artist",
            "album": "Test Album",
            "year": "2024",
            "bpm": result["bpm"],
            "key": result["key"],
        },
    )
    check("tags are written", note == "Tags written.", note)

    back = tags.read_text_tags(new_path)
    check("title tag is readable", back.get("title") == "Test Song", str(back))
    tag_bpm, tag_key = tags.read_bpm_key(new_path)
    check("bpm tag is readable", tag_bpm == result["bpm"], str(tag_bpm))
    check("key tag is readable", tag_key == result["key"], str(tag_key))

    naming.log_rename(
        {"old_name": old_path.name, "new_name": new_path.name, "quality": low["label"]}
    )
    entries = naming.read_log(5)
    check(
        "log keeps the old name",
        bool(entries) and entries[0].get("old_name") == old_path.name,
        str(entries[0]) if entries else "empty",
    )

    check(
        "garbage file names are cleaned for the search",
        identify.clean_query("07 - Some_Song (Official Video).mp3") == "Some Song",
        identify.clean_query("07 - Some_Song (Official Video).mp3"),
    )

    check(
        "placeholder names are not searched",
        identify.looks_like_placeholder("track02") and not identify.looks_like_placeholder("Wonderwall"),
        identify.clean_query("track02.mp3"),
    )

    exe, script = contextmenu.launcher()
    check("menu command points at a real launcher", Path(script).exists(), script)

    print("\nLive MusicBrainz search:")
    try:
        found = identify.identify(
            str(files["low"]), {"acoustid_key": "", "match_threshold": 0.76}, {}
        )
        print("   result:", found)
    except Exception as exc:  # noqa: BLE001 - network is not always there
        print("   skipped:", exc)

    print(f"\nTest files left in: {work}")
    print(f"\n{len(failures)} failure(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
