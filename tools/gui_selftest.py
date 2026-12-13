"""Open the real window, load a file, press rename, then check the result."""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tkinterdnd2 import TkinterDnD  # noqa: E402

from songfix import naming, tags  # noqa: E402
from songfix.gui import App  # noqa: E402


def main() -> int:
    source = ROOT / "test-audio" / "track02.mp3"
    if not source.exists():
        print("run tools/make_test_audio.py first")
        return 1

    work = Path(tempfile.mkdtemp(prefix="songfix-gui-"))
    target = work / "track02.mp3"
    shutil.copy(source, target)

    root = TkinterDnD.Tk()
    app = App(root, [])
    app.set_file(target)

    deadline = time.time() + 180
    while time.time() < deadline:
        root.update()
        if app.result and not app.busy:
            break
        time.sleep(0.05)

    if not app.result:
        print("FAIL  the window did not finish reading the file")
        root.destroy()
        return 1

    print("banner:", app.banner.cget("text"))
    print("name in the box:", app.name_var.get())

    app.name_var.set("Test Song - Test Artist - 120 - C major - 128kbps")
    app.do_rename(True)
    root.update()

    after = Path(app.path)
    print("path after rename:", after)
    print("status:", app.status.cget("text"))
    print("tags:", tags.read_text_tags(after))
    print("log:", naming.read_log(1))
    root.destroy()

    ok = after.name == "Test Song - Test Artist - 120 - C major - 128kbps.mp3" and after.exists()
    print("\nPASS" if ok else "\nFAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
