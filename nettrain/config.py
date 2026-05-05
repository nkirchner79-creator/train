"""Config: XDG paths, settings load, env wiring."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    repo_root: Path
    state_dir: Path
    db_path: Path
    conversations_dir: Path
    render_cache_dir: Path
    settings_path: Path
    content_dir: Path
    assets_dir: Path
    sounds_dir: Path
    diagrams_dir: Path
    vendor_dir: Path
    devtalk_dir: Path
    scripts_dir: Path


@dataclass
class Settings:
    sound_enabled: bool = True
    audio_trace_path: str | None = None  # if set, write to file instead of playing
    no_color: bool = False
    assistant_model_override: str | None = None
    assistant_default_model: str = "claude-sonnet-4-6"
    poll_seconds: int = 300  # 5-min cadence per operator directive
    extra: dict = field(default_factory=dict)


def repo_root() -> Path:
    """Resolve the repo root deterministically."""
    here = Path(__file__).resolve()
    # nettrain/config.py → repo root is two parents up
    return here.parents[1]


def paths() -> Paths:
    home = Path.home()
    state = home / ".nettrain"
    state.mkdir(parents=True, exist_ok=True)
    (state / "conversations").mkdir(exist_ok=True)
    (state / "render-cache").mkdir(exist_ok=True)

    rr = repo_root()
    return Paths(
        repo_root=rr,
        state_dir=state,
        db_path=state / "progress.db",
        conversations_dir=state / "conversations",
        render_cache_dir=state / "render-cache",
        settings_path=state / "settings.toml",
        content_dir=rr / "content",
        assets_dir=rr / "assets",
        sounds_dir=rr / "assets" / "sounds",
        diagrams_dir=rr / "assets" / "diagrams",
        vendor_dir=rr / "vendor",
        devtalk_dir=rr / "devtalk",
        scripts_dir=rr / "scripts",
    )


def load_settings() -> Settings:
    p = paths()
    s = Settings()
    if p.settings_path.exists():
        try:
            data = tomllib.loads(p.settings_path.read_text(encoding="utf-8"))
            s.sound_enabled = bool(data.get("sound_enabled", s.sound_enabled))
            s.no_color = bool(data.get("no_color", s.no_color))
            s.assistant_model_override = data.get("assistant_model") or None
            s.poll_seconds = int(data.get("poll_seconds", s.poll_seconds))
            s.extra = data.get("extra", {}) or {}
        except tomllib.TOMLDecodeError as e:
            import sys as _sys
            print(f"nettrain: settings.toml at {p.settings_path} is malformed "
                  f"({e}); using defaults.", file=_sys.stderr)
        except (KeyError, ValueError, TypeError) as e:
            import sys as _sys
            print(f"nettrain: settings.toml at {p.settings_path} has invalid value "
                  f"({type(e).__name__}: {e}); using defaults.", file=_sys.stderr)
    # env overrides
    if os.environ.get("NETTRAIN_AUDIO_TRACE"):
        s.audio_trace_path = os.environ["NETTRAIN_AUDIO_TRACE"]
        s.sound_enabled = False  # trace replaces playback
    if os.environ.get("NETTRAIN_NO_COLOR") == "1":
        s.no_color = True
    if os.environ.get("NETTRAIN_NO_SOUND") == "1":
        s.sound_enabled = False
    return s
