"""Non-blocking sound cues via simpleaudio.

If NETTRAIN_AUDIO_TRACE is set (or settings.audio_trace_path), playback is replaced
with line-appended trace logging — used by self-validation to record what would have
played without needing audio hardware.
"""
from __future__ import annotations

import datetime as _dt
import shutil
import subprocess
from pathlib import Path

from .config import Settings, paths

CUES = ("correct", "incorrect", "next_item", "next_section",
        "lesson_complete", "streak", "hint")


class SoundPlayer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._enabled = settings.sound_enabled
        self.trace_path: Path | None = None
        self._player: list[str] | None = None
        if settings.audio_trace_path:
            self.trace_path = Path(settings.audio_trace_path)
            self.trace_path.parent.mkdir(parents=True, exist_ok=True)
            return
        if not self._enabled:
            return
        for binary, args in (("paplay", []), ("aplay", ["-q"])):
            if shutil.which(binary):
                self._player = [binary, *args]
                return
        self._enabled = False
        import sys as _sys
        print("nettrain: audio disabled (no aplay/paplay on PATH); use --no-sound to silence.",
              file=_sys.stderr)

    def play(self, name: str) -> None:
        if name not in CUES:
            return
        if self.trace_path is not None:
            ts = _dt.datetime.now().isoformat(timespec="milliseconds")
            with self.trace_path.open("a", encoding="utf-8") as fh:
                fh.write(f"{ts} {name}\n")
            return
        if not self._enabled or self._player is None:
            return
        wav = paths().sounds_dir / f"{name}.wav"
        if not wav.exists():
            return
        try:
            subprocess.Popen(
                [*self._player, str(wav)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            return
