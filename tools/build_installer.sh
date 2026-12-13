#!/usr/bin/env bash
# Build SongFix.exe, then wrap it in the NSIS installer.
# Run from the project root:  bash tools/build_installer.sh

set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f installer/bin/ffmpeg.exe ]; then
  echo "installer/bin/ffmpeg.exe is missing."
  echo "Copy ffmpeg.exe from https://www.gyan.dev/ffmpeg/builds/ (essentials build) to installer/bin/"
  exit 1
fi

echo "== 1/2 PyInstaller =="
python -m PyInstaller --noconfirm --clean installer/songfix.spec

echo "== 2/2 NSIS =="
MAKENSIS="$(command -v makensis || true)"
if [ -z "$MAKENSIS" ]; then
  for guess in "/c/Program Files (x86)/NSIS/makensis.exe" "/c/Program Files/NSIS/makensis.exe"; do
    if [ -x "$guess" ]; then MAKENSIS="$guess"; break; fi
  done
fi
if [ -z "$MAKENSIS" ]; then
  echo "makensis was not found. Install NSIS: winget install NSIS.NSIS"
  exit 1
fi

cd installer
"$MAKENSIS" songfix.nsi
cd ..

ls -lh dist/SongFix-Setup-*.exe
echo "Done."
