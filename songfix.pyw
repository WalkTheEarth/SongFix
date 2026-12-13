"""SongFix launcher. The Explorer right-click entry runs this file."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from songfix.__main__ import cli  # noqa: E402

raise SystemExit(cli())
