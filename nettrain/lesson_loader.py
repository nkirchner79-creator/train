"""Parse lesson TOML + body markdown."""
from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path

from .config import paths
from .models import Lesson, lesson_from_dict


class LessonValidationError(Exception):
    pass


def _validate(data: dict, path: Path) -> None:
    for key in ("slug", "title", "track", "tier"):
        if key not in data:
            raise LessonValidationError(f"{path}: missing required field '{key}'")
    if data["track"] not in ("netauto", "sdwan", "evpn"):
        raise LessonValidationError(f"{path}: track must be netauto|sdwan|evpn")
    if not (1 <= int(data["tier"]) <= 4):
        raise LessonValidationError(f"{path}: tier must be 1..4")


def _hash(toml_text: str, body_text: str) -> str:
    h = hashlib.sha256()
    h.update(toml_text.encode("utf-8"))
    h.update(b"\n---\n")
    h.update(body_text.encode("utf-8"))
    return h.hexdigest()


def load_one(slug: str) -> Lesson:
    base = paths().content_dir / "lessons" / slug
    toml_path = base / "lesson.toml"
    body_path = base / "body.md"
    if not toml_path.exists():
        raise LessonValidationError(f"missing lesson.toml at {toml_path}")
    toml_text = toml_path.read_text(encoding="utf-8")
    data = tomllib.loads(toml_text)
    _validate(data, toml_path)
    body_text = body_path.read_text(encoding="utf-8") if body_path.exists() else ""
    return lesson_from_dict(
        data, body=body_text,
        body_path=str(body_path), toml_path=str(toml_path),
        content_hash=_hash(toml_text, body_text),
    )


def load_all() -> list[Lesson]:
    root = paths().content_dir / "lessons"
    if not root.exists():
        return []
    out: list[Lesson] = []
    for d in sorted(root.iterdir()):
        if d.is_dir() and (d / "lesson.toml").exists():
            out.append(load_one(d.name))
    return out


# NOTE: external content/cards/*.toml authoring path was removed in Round 2 —
# all cards live in lesson.toml. Cross-lesson decks (e.g. "interview-quickfire")
# are virtual: filter by the `deck` field at review time.

