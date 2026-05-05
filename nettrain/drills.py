"""Mock-step drills sourced from prior lessons."""
from __future__ import annotations

from . import srs
from .lesson_loader import load_one


def list_due(conn, limit: int = 20) -> list[dict]:
    return srs.due_drills(conn, limit=limit)


def get_drill_check(drill_row: dict):
    """Resolve a drill row to (lesson, check) by parsing source_check_id 'sec:check'."""
    lesson = load_one(drill_row["source_lesson"])
    sc = drill_row["source_check_id"]
    if ":" not in sc:
        return lesson, None
    sec_id, check_id = sc.split(":", 1)
    for s in lesson.sections:
        if s.id == sec_id:
            for c in s.checks:
                if c.id == check_id:
                    return lesson, c
    return lesson, None
