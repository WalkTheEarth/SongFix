"""Add or remove the Explorer right-click entry. No admin rights needed."""

from __future__ import annotations

import sys
import winreg
from pathlib import Path

from .settings import AUDIO_EXTS

MENU_KEY = "SongFix"
MENU_LABEL = "Fix with SongFix"


def launcher() -> tuple[str, str]:
    """(executable, script path) for the shell command. Script is empty when frozen."""
    if getattr(sys, "frozen", False):
        return sys.executable, ""
    root = Path(__file__).resolve().parent.parent
    script = root / "songfix.pyw"
    if not script.exists():
        script = root / "songfix" / "__main__.py"
    python = Path(sys.executable)
    windowed = python.with_name("pythonw.exe")
    exe = windowed if windowed.exists() else python
    return str(exe), str(script)


def command_line() -> str:
    exe, script = launcher()
    if not script:
        return f'"{exe}" "%1"'
    return f'"{exe}" "{script}" "%1"'


def _key_path(ext: str) -> str:
    return rf"Software\Classes\SystemFileAssociations\{ext}\shell\{MENU_KEY}"


def install(exts=AUDIO_EXTS) -> str:
    """Write the menu entries. Returns a message for the window."""
    exe, _script = launcher()
    count = 0
    for ext in exts:
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _key_path(ext)) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, MENU_LABEL)
                winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, MENU_LABEL)
                winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, f"{exe},0")
            with winreg.CreateKey(
                winreg.HKEY_CURRENT_USER, _key_path(ext) + r"\command"
            ) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command_line())
            count += 1
        except OSError:
            continue
    if not count:
        return "The menu entry could not be installed."
    return f"Right-click menu entry added for {count} file types."


def uninstall(exts=AUDIO_EXTS) -> str:
    """Remove the menu entries. Returns a message for the window."""
    count = 0
    for ext in exts:
        for suffix in (r"\command", ""):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _key_path(ext) + suffix)
                count += 1
            except FileNotFoundError:
                pass
            except OSError:
                pass
    if not count:
        return "There was no menu entry to remove."
    return f"Right-click menu entry removed for {len(exts)} file types."


def is_installed(ext: str = ".mp3") -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _key_path(ext) + r"\command"):
            return True
    except OSError:
        return False
