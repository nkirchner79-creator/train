"""Non-blocking sound cues via simpleaudio.

If NETTRAIN_AUDIO_TRACE is set (or settings.audio_trace_path), playback is replaced
with line-appended trace logging — used by self-validation to record what would have
played without needing audio hardware.
"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path

from .config import Settings, paths

CUES = ("correct", "incorrect", "next_item", "next_section",
        "lesson_complete", "streak", "hint")


class SoundPlayer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._sa = None
        self._enabled = settings.sound_enabled
        self.trace_path: Path | None = None
        if settings.audio_trace_path:
            self.trace_path = Path(settings.audio_trace_path)
            self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        if self._enabled and self.trace_path is None:
            try:
                import simpleaudio  # type: ignore
                self._sa = simpleaudio
            except ImportError as e:
                self._sa = None
                self._enabled = False
                self._init_error = str(e)
                import sys as _sys
                print(f"nettrain: audio disabled (simpleaudio unavailable: {e}). "
                      f"Install libasound2-dev + reinstall simpleaudio, or use --no-sound.",
                      file=_sys.stderr)

    def play(self, name: str) -> None:
        if name not in CUES:
            return
        if self.trace_path is not None:
            ts = _dt.datetime.now().isoformat(timespec="milliseconds")
            with self.trace_path.open("a", encoding="utf-8") as fh:
                fh.write(f"{ts} {name}\n")
            return
        if not self._enabled or self._sa is None:
            return
        wav = paths().sounds_dir / f"{name}.wav"
        if not wav.exists():
            return
        try:
            obj = self._sa.WaveObject.from_wave_file(str(wav))
            obj.play()  # non-blocking
        except Exception:
            return
