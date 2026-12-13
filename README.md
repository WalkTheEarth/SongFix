# SongFix

Right-click an audio file, check its quality, find the real song, rename it and write the tags.

## What it does

1. **Quality check.** SongFix reads the bitrate. Above your limit you see **High quality!**, below it you see **Low quality**. The format, bitrate, sample rate, channels and length are shown under the banner.
2. **Music ID.** SongFix looks for a near match with:
   - the tags already in the file,
   - an AcoustID fingerprint (optional, needs a free key),
   - Shazam (optional, needs the `shazamio` package),
   - a MusicBrainz search on the cleaned file name.
3. **Tempo and key.** Taken from the tags when they are there. When they are missing, SongFix calculates them from the audio with ffmpeg and numpy.
4. **New name.** `Song name - Artist - BPM - Key - Quality`, for example `Crystal Castles - Alice Practice - 132 - A minor - 320kbps`. You can edit the name in the window before you rename.
5. **Log.** Every rename adds one line with the old name and the new name to `%APPDATA%\SongFix\rename-log.txt`. Open it with the **Log** button in the window.

The window always shows the name the file had before, so a file called `track02.mp3` never loses that history.

## Install

```bash
pip install -r requirements.txt
```

ffmpeg must be on PATH for tempo and key detection. Everything else is optional.

## Use

```bash
python songfix.pyw "C:\Music\track02.mp3"
```

- **Right-click menu:** run `python -m songfix --install-menu` once, or press **Settings → Add right-click menu** in the window. The entry is called **Fix with SongFix**. It is written under `HKCU`, so no admin rights are needed.
- **Drag and drop:** drop one audio file on the window.
- **Remove the menu:** `python -m songfix --uninstall-menu`.

## Install for other people

Build the setup file once:

```bash
bash tools/build_installer.sh
```

That makes `dist/SongFix-Setup-0.1.0.exe` (about 53 MB). Give that one file to anyone.

- It installs for the current user only. No admin rights, no UAC prompt.
- It puts the app in `%LOCALAPPDATA%\Programs\SongFix` and adds a Start Menu shortcut.
- The components page lets the user turn the **Fix with SongFix** right-click entry on or off. It covers 12 audio types.
- ffmpeg travels inside the setup file, so the other PC needs nothing installed.
- Windows "Apps & features" removes the app and every right-click entry.
- Settings and the rename log in `%APPDATA%\SongFix` stay after an uninstall.

The build needs PyInstaller and NSIS 3 (`winget install NSIS.NSIS`). Copy `ffmpeg.exe` from the essentials build at <https://www.gyan.dev/ffmpeg/builds/> to `installer/bin/` before the build.

The build script runs PyInstaller with `installer/songfix.spec`, then NSIS with `installer/songfix.nsi`.

## Settings

The **Settings** button holds the bitrate limit (320 kbps by default), the AcoustID key and the tag option. Lossless files (FLAC, WAV, ALAC) are always high quality. The settings file is `%APPDATA%\SongFix\settings.json`.

- AcoustID key: free from <https://acoustid.org/new-api-key>. It also needs the `fpcalc` tool from Chromaprint on PATH.
- Shazam: `pip install shazamio`. SongFix uses it automatically when it is installed.

## Tags written

- MP3 and WAV: ID3v2.3 `TIT2`, `TPE1`, `TALB`, `TDRC`, `TBPM`, `TKEY`.
- FLAC, OGG, Opus: Vorbis comments `title`, `artist`, `album`, `date`, `bpm`, `key`.
- M4A: `©nam`, `©ART`, `©alb`, `©day`, `tmpo`, and a free-form `KEY` atom.

## Test

```bash
python tools/selftest.py
```

It makes a 120 BPM C major test tone with ffmpeg, then checks the quality verdict, the tempo, the key, the rename, the tags and the log.

## Limits

- One file at a time.
- A text match can be wrong. Check the name in the window before you press rename.
- Tempo is reported between 70 and 180 BPM, so half and double tempo are folded into that range.
