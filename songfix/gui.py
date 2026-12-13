"""The SongFix window. One file at a time: quality, match, tempo, key, rename."""

from __future__ import annotations

import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import analysis, contextmenu, identify, naming, probe, tags
from . import settings as cfg

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except Exception:  # noqa: BLE001 - drag and drop is optional
    HAS_DND = False

HIGH_COLOR = "#1a7f37"
LOW_COLOR = "#b35900"
IDLE_COLOR = "#3b3b3b"
MUTED = "#666666"


class App:
    def __init__(self, root, args=None):
        self.root = root
        self.cfg = cfg.load()
        self.queue: queue.Queue = queue.Queue()
        self.result: dict | None = None
        self.path: Path | None = None
        self.busy = False

        root.title("SongFix")
        root.geometry("860x700")
        root.minsize(680, 600)
        self._build()
        self.root.after(100, self._poll)

        files = [arg for arg in (args or []) if not arg.startswith("--")]
        if files:
            self.root.after(250, lambda: self.set_file(files[0]))
        else:
            self.set_idle()

    # ---------------------------------------------------------------- layout
    def _build(self) -> None:
        # The new-name box and the buttons stay pinned to the bottom edge.
        bottom = ttk.Frame(self.root, padding=(12, 0, 12, 10))
        bottom.pack(side="bottom", fill="x")
        bottom.columnconfigure(0, weight=1)

        outer = ttk.Frame(self.root, padding=(12, 12, 12, 6))
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)

        self.drop = tk.Label(
            outer,
            text='Drag an audio file here, or right-click a song and pick "Fix with SongFix"',
            height=2,
            relief="groove",
            bg="#eeeeee",
            fg="#444444",
            font=("Segoe UI", 10),
            justify="center",
        )
        self.drop.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        if HAS_DND:
            try:
                self.drop.drop_target_register(DND_FILES)
                self.drop.dnd_bind("<<Drop>>", self._on_drop)
                self.root.drop_target_register(DND_FILES)
                self.root.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:  # noqa: BLE001 - tkdnd is not always there
                pass

        self.banner = tk.Label(
            outer, text="Ready", font=("Segoe UI", 22, "bold"), fg=IDLE_COLOR, anchor="w"
        )
        self.banner.grid(row=1, column=0, sticky="ew")

        self.summary = ttk.Label(outer, text="", wraplength=760, justify="left")
        self.summary.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        file_frame = ttk.LabelFrame(outer, text="The file", padding=8)
        file_frame.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        file_frame.columnconfigure(1, weight=1)
        ttk.Label(file_frame, text="Name before:").grid(row=0, column=0, sticky="nw")
        self.lbl_old = ttk.Label(file_frame, text="\u2014", wraplength=640, justify="left")
        self.lbl_old.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        ttk.Label(file_frame, text="Tags in file:").grid(row=1, column=0, sticky="nw", pady=(6, 0))
        self.lbl_tags = ttk.Label(file_frame, text="\u2014", wraplength=640, justify="left")
        self.lbl_tags.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(6, 0))

        match_frame = ttk.LabelFrame(outer, text="Music ID", padding=8)
        match_frame.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        match_frame.columnconfigure(0, weight=1)
        self.lbl_match = ttk.Label(match_frame, text="\u2014", wraplength=750, justify="left")
        self.lbl_match.grid(row=0, column=0, sticky="ew")

        audio_frame = ttk.LabelFrame(outer, text="Tempo and key", padding=8)
        audio_frame.grid(row=5, column=0, sticky="ew", pady=(0, 8))
        audio_frame.columnconfigure(0, weight=1)
        self.lbl_audio = ttk.Label(audio_frame, text="\u2014", wraplength=750, justify="left")
        self.lbl_audio.grid(row=0, column=0, sticky="ew")

        name_frame = ttk.LabelFrame(bottom, text="New name", padding=8)
        name_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        name_frame.columnconfigure(0, weight=1)
        self.name_var = tk.StringVar()
        self.entry = tk.Entry(name_frame, textvariable=self.name_var, font=("Segoe UI", 11))
        self.entry.grid(row=0, column=0, sticky="ew")
        ttk.Label(
            name_frame,
            text="Song name - Artist - BPM - Key - Quality. Change it before you rename.",
            foreground=MUTED,
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        buttons = ttk.Frame(bottom)
        buttons.grid(row=1, column=0, sticky="ew")
        self.btn_rename = ttk.Button(
            buttons, text="Rename + write tags", command=lambda: self.do_rename(True)
        )
        self.btn_rename.pack(side="left")
        self.btn_rename_plain = ttk.Button(
            buttons, text="Rename only", command=lambda: self.do_rename(False)
        )
        self.btn_rename_plain.pack(side="left", padx=6)
        ttk.Button(buttons, text="Log", command=self.show_log).pack(side="left")
        ttk.Button(buttons, text="Settings", command=self.show_settings).pack(side="left", padx=6)
        ttk.Button(buttons, text="Close", command=self.root.destroy).pack(side="right")

        self.status = ttk.Label(bottom, text="", foreground="#555555", wraplength=790, justify="left")
        self.status.grid(row=2, column=0, sticky="ew", pady=(8, 0))

    def _fit_grow(self) -> None:
        """Grow the window when the text needs more room. Never shrink it."""
        self.root.update_idletasks()
        needed = self.root.winfo_reqheight()
        current = self.root.winfo_height()
        limit = self.root.winfo_screenheight() - 110
        target = min(limit, max(current, needed))
        if target > current:
            self.root.geometry(f"{self.root.winfo_width()}x{target}")

    # ---------------------------------------------------------------- states
    def set_idle(self) -> None:
        self.banner.config(text="Ready", fg=IDLE_COLOR)
        self.summary.config(text="Pick one audio file to check.")
        self.lbl_old.config(text="\u2014")
        self.lbl_tags.config(text="\u2014")
        self.lbl_match.config(text="\u2014")
        self.lbl_audio.config(text="\u2014")
        self.name_var.set("")
        self.status.config(text="")
        # Not busy: a drop or a right-click file must still be accepted here.
        self.busy = False
        self.btn_rename.config(state="disabled")
        self.btn_rename_plain.config(state="disabled")

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.btn_rename.config(state=state)
        self.btn_rename_plain.config(state=state)

    def _on_drop(self, event) -> None:
        try:
            files = self.root.tk.splitlist(event.data)
        except Exception:  # noqa: BLE001
            files = [event.data]
        if files:
            self.set_file(files[0])

    # ---------------------------------------------------------------- work
    def set_file(self, path) -> None:
        if self.busy:
            return
        candidate = Path(str(path).strip().strip('"'))
        if candidate.is_dir():
            messagebox.showinfo("SongFix", "Drop an audio file, not a folder.")
            return
        if not candidate.exists():
            messagebox.showerror("SongFix", f"The file is not there:\n{candidate}")
            return

        self.path = candidate
        self.result = None
        self.set_busy(True)
        self.banner.config(text="Reading\u2026", fg=IDLE_COLOR)
        self.summary.config(text=str(candidate))
        self.lbl_old.config(text=candidate.name)
        self.lbl_tags.config(text="\u2014")
        self.lbl_match.config(text="Looking for the real song\u2026")
        self.lbl_audio.config(text="Working out tempo and key\u2026")
        self.name_var.set("")
        self.status.config(text="Working\u2026")
        threading.Thread(target=self._work, args=(candidate,), daemon=True).start()

    def _work(self, path: Path) -> None:
        try:
            info = probe.probe(path)
            if info["error"]:
                self.queue.put(("error", info["error"], str(path)))
                return

            verdict = probe.quality(info, int(self.cfg.get("threshold_kbps", 320)))
            existing = tags.read_text_tags(path)
            tag_bpm, tag_key = tags.read_bpm_key(path)

            data = {
                "info": info,
                "quality": verdict,
                "tags": existing,
                "bpm": tag_bpm,
                "key": tag_key,
                "bpm_source": "tags" if tag_bpm else "",
                "key_source": "tags" if tag_key else "",
                "analysis_note": "",
                "match": None,
                "new_title": "",
            }

            if not tag_bpm or not tag_key:
                calculated = analysis.analyze(str(path))
                if not data["bpm"] and calculated.get("bpm"):
                    data["bpm"] = calculated["bpm"]
                    data["bpm_source"] = "calculated"
                if not data["key"] and calculated.get("key"):
                    data["key"] = calculated["key"]
                    data["key_source"] = "calculated"
                data["analysis_note"] = calculated.get("error") or ""

            data["match"] = identify.identify(str(path), self.cfg, existing)
            data["new_title"] = naming.build_title(
                data["match"],
                data["bpm"],
                data["key"],
                verdict["label"],
                fallback_name=naming.sanitize(path.stem, 100),
            )
            self.queue.put(("ok", data, str(path)))
        except Exception as exc:  # noqa: BLE001 - the window shows the reason
            self.queue.put(("error", f"{type(exc).__name__}: {exc}", str(path)))

    def _poll(self) -> None:
        try:
            while True:
                kind, payload, _path = self.queue.get_nowait()
                if kind == "ok":
                    self._show(payload)
                else:
                    self._fail(payload)
        except queue.Empty:
            pass
        self.root.after(120, self._poll)

    def _fail(self, message: str) -> None:
        self.banner.config(text="Cannot read", fg=LOW_COLOR)
        self.summary.config(text=message)
        self.set_busy(False)
        self.status.config(text="")
        self._fit_grow()

    # ---------------------------------------------------------------- show
    def _show(self, data: dict) -> None:
        self.result = data
        verdict = data["quality"]
        self.banner.config(
            text=verdict["text"], fg=HIGH_COLOR if verdict["high"] else LOW_COLOR
        )
        self.summary.config(text=verdict["summary"])
        self.lbl_old.config(text=data["info"]["name"])

        existing = data["tags"]
        if existing:
            parts = [
                f"{label}: {existing[key]}"
                for key, label in (
                    ("title", "title"),
                    ("artist", "artist"),
                    ("album", "album"),
                    ("year", "year"),
                )
                if existing.get(key)
            ]
            self.lbl_tags.config(text=", ".join(parts) if parts else "Tags are empty.")
        else:
            self.lbl_tags.config(text="No tags in this file.")

        match = data["match"]
        if match:
            lines = [f'{match["title"]} \u2014 {match.get("artist") or "unknown artist"}']
            extra = []
            if match.get("album"):
                extra.append(f'album: {match["album"]}')
            if match.get("year"):
                extra.append(f'year: {match["year"]}')
            if extra:
                lines.append(", ".join(extra))
            confidence = float(match.get("confidence") or 0.0)
            lines.append(f'Near match from {match.get("source")} \u00b7 {confidence:.0%} sure')
            self.lbl_match.config(text="\n".join(lines))
        else:
            self.lbl_match.config(
                text=(
                    "No near match found. The song name stays as the old file name. "
                    "Type the right name in the box below if you know it."
                )
            )

        bpm_text = (
            f'{data["bpm"]} BPM ({data["bpm_source"]})' if data["bpm"] else "BPM unknown"
        )
        key_text = (
            f'{data["key"]} ({data["key_source"]})' if data["key"] else "Key unknown"
        )
        audio_text = f"Tempo: {bpm_text}   \u00b7   Key: {key_text}"
        if data["analysis_note"]:
            audio_text += "\n" + data["analysis_note"]
        self.lbl_audio.config(text=audio_text)

        self.name_var.set(data["new_title"])
        self.set_busy(False)
        self.status.config(text="Check the new name, then rename.")
        self._fit_grow()

    # ---------------------------------------------------------------- rename
    def do_rename(self, write_tags: bool) -> None:
        if not self.result or not self.path:
            return
        new_name = self.name_var.get().strip()
        if not new_name:
            messagebox.showwarning("SongFix", "The new name is empty.")
            return

        try:
            old_path, new_path = naming.rename(self.path, new_name)
        except OSError as exc:
            messagebox.showerror("SongFix", f"The rename failed: {exc}")
            return

        data = self.result
        match = data["match"] or {}
        meta = {
            "title": match.get("title") or naming.sanitize(old_path.stem, 100),
            "artist": match.get("artist") or "",
            "album": match.get("album") or "",
            "year": match.get("year") or "",
            "bpm": data["bpm"],
            "key": data["key"],
        }

        tag_note = ""
        if write_tags and self.cfg.get("write_tags", True):
            tag_note = tags.write_tags(new_path, meta)

        if old_path != new_path:
            naming.log_rename(
                {
                    "old_path": str(old_path),
                    "new_path": str(new_path),
                    "old_name": old_path.name,
                    "new_name": new_path.name,
                    "title": meta["title"],
                    "artist": meta["artist"],
                    "bpm": meta["bpm"],
                    "key": meta["key"],
                    "quality": data["quality"]["label"],
                    "source": match.get("source") or "none",
                }
            )

        self.path = new_path
        data["info"]["name"] = new_path.name
        self.lbl_old.config(text=f"{old_path.name}\n\u2192  {new_path.name}")
        if old_path == new_path:
            self.status.config(text=f"The name did not change. {tag_note}".strip())
        else:
            self.status.config(text=f"Renamed. Saved to the log. {tag_note}".strip())

    # ---------------------------------------------------------------- dialogs
    def show_log(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("SongFix log")
        window.geometry("760x460")
        window.transient(self.root)

        frame = ttk.Frame(window, padding=10)
        frame.pack(fill="both", expand=True)

        text = tk.Text(frame, wrap="word", font=("Consolas", 9))
        text.pack(fill="both", expand=True)

        entries = naming.read_log(200)
        if not entries:
            text.insert("1.0", "The log is empty.\n\nRename a file and it will show up here.")
        else:
            for entry in entries:
                text.insert(
                    "1.0",
                    f'{entry.get("time", "")}  {entry.get("old_name", "")}\n'
                    f'    \u2192 {entry.get("new_name", "")}\n'
                    f'    title: {entry.get("title", "")} | artist: {entry.get("artist", "")} | '
                    f'bpm: {entry.get("bpm", "")} | key: {entry.get("key", "")} | '
                    f'quality: {entry.get("quality", "")} | source: {entry.get("source", "")}\n\n',
                )
        text.config(state="disabled")

        bar = ttk.Frame(window, padding=(10, 0, 10, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="Open the log file", command=lambda: os.startfile(cfg.log_path())).pack(
            side="left"
        )
        ttk.Button(bar, text="Close", command=window.destroy).pack(side="right")
        ttk.Label(bar, text=str(cfg.log_path()), foreground=MUTED).pack(side="left", padx=10)

    def show_settings(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("SongFix settings")
        window.transient(self.root)
        window.resizable(False, False)

        frame = ttk.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Low quality below this bitrate (kbps):").grid(
            row=0, column=0, sticky="w"
        )
        threshold = tk.StringVar(value=str(self.cfg.get("threshold_kbps", 320)))
        tk.Spinbox(
            frame, from_=32, to=1411, increment=32, textvariable=threshold, width=8
        ).grid(row=0, column=1, sticky="w", padx=8)

        ttk.Label(frame, text="AcoustID key (optional):").grid(
            row=1, column=0, sticky="w", pady=(10, 0)
        )
        key_var = tk.StringVar(value=self.cfg.get("acoustid_key", ""))
        ttk.Entry(frame, textvariable=key_var, width=42).grid(
            row=1, column=1, sticky="ew", padx=8, pady=(10, 0)
        )
        ttk.Label(
            frame,
            text="Free key from acoustid.org/new-api-key. Needs fpcalc on PATH.",
            foreground=MUTED,
        ).grid(row=2, column=1, sticky="w", padx=8)

        write_var = tk.BooleanVar(value=bool(self.cfg.get("write_tags", True)))
        ttk.Checkbutton(frame, text="Write tags when a file is renamed", variable=write_var).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(12, 0)
        )

        ttk.Separator(frame, orient="horizontal").grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=12
        )

        installed = contextmenu.is_installed(".mp3")
        ttk.Label(
            frame,
            text="Explorer right-click entry: " + ("installed" if installed else "not installed"),
        ).grid(row=5, column=0, columnspan=2, sticky="w")

        note = ttk.Label(frame, text="", foreground=MUTED, wraplength=420, justify="left")
        note.grid(row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))

        def save() -> None:
            try:
                value = int(float(threshold.get()))
            except ValueError:
                messagebox.showerror("SongFix", "The bitrate limit must be a number.", parent=window)
                return
            self.cfg.update(
                {
                    "threshold_kbps": max(0, min(1600, value)),
                    "acoustid_key": key_var.get().strip(),
                    "write_tags": bool(write_var.get()),
                }
            )
            cfg.save(self.cfg)
            note.config(text="Saved.")
            if self.path and self.path.exists():
                self.set_file(self.path)
            window.after(500, window.destroy)

        ttk.Button(frame, text="Add right-click menu", command=lambda: note.config(text=contextmenu.install())).grid(
            row=6, column=0, sticky="w", pady=(6, 0)
        )
        ttk.Button(
            frame, text="Remove right-click menu", command=lambda: note.config(text=contextmenu.uninstall())
        ).grid(row=6, column=1, sticky="w", padx=8, pady=(6, 0))

        button_bar = ttk.Frame(frame)
        button_bar.grid(row=8, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(button_bar, text="Save and close", command=save).pack(side="right")
        ttk.Button(button_bar, text="Cancel", command=window.destroy).pack(side="right", padx=8)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001 - older Windows or no display
        pass

    root = TkinterDnD.Tk() if HAS_DND else tk.Tk()
    App(root, args)
    root.mainloop()
    return 0
