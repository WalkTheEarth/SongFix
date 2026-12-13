"""Entry point: python -m songfix [file] [--install-menu] [--uninstall-menu]"""

from __future__ import annotations

import sys

from . import __version__, contextmenu
from . import settings as cfg
from .gui import main


def cli() -> int:
    args = sys.argv[1:]
    if "--version" in args:
        print(f"SongFix {__version__}")
        return 0
    if "--install-menu" in args:
        print(contextmenu.install())
        return 0
    if "--uninstall-menu" in args:
        print(contextmenu.uninstall())
        return 0
    if "--where" in args:
        print(cfg.app_dir())
        return 0
    return main(args)


if __name__ == "__main__":
    raise SystemExit(cli())
