"""Drive a lesson session: render → check → grade → sound → record."""
from __future__ import annotations

import time
from pathlib import Path

from . import grader as _grader
from .lesson_loader import load_one
from .models import Check, Lesson


def _render_check(ui, check: Check) -> None:
    ui.print("")
    ui.print(f"  [check {check.id}] ({check.kind})")
    ui.print(f"  {check.prompt}")
    if check.choices:
        for i, ch in enumerate(check.choices, 1):
            ui.print(f"    {i}. {ch}")


def _read_answer(ui, check: Check) -> str:
    if check.kind == "pytest":
        return "<pytest>"
    return ui.prompt("> ")


def run_lesson(slug: str, *, ui, sounds, conn, assistant=None) -> dict:
    lesson = load_one(slug)
    return _run(lesson, ui=ui, sounds=sounds, conn=conn, assistant=assistant)


def _ensure_lesson_row(conn, lesson: Lesson) -> None:
    conn.execute(
        "INSERT INTO lesson (slug, title, track, tier, content_hash) VALUES (?,?,?,?,?) "
        "ON CONFLICT(slug) DO UPDATE SET title=excluded.title, track=excluded.track, "
        "tier=excluded.tier, content_hash=excluded.content_hash, "
        "updated_at=datetime('now')",
        (lesson.slug, lesson.title, lesson.track, lesson.tier, lesson.content_hash),
    )
    conn.commit()


def _run(lesson: Lesson, *, ui, sounds, conn, assistant) -> dict:
    _ensure_lesson_row(conn, lesson)
    ui.header(f"{lesson.slug}  ·  {lesson.title}")
    if lesson.body:
        ui.markdown(lesson.body)

    cur = conn.execute(
        "INSERT INTO session (lesson_slug) VALUES (?)", (lesson.slug,)
    )
    session_id = cur.lastrowid
    conn.commit()

    correct = 0
    total = 0
    for sec_idx, sec in enumerate(lesson.sections):
        ui.header(f"Section: {sec.title}")
        for c_idx, check in enumerate(sec.checks):
            _render_check(ui, check)
            t0 = time.time()
            given = _read_answer(ui, check)
            ok, score, detail = _grader.grade(
                check, given,
                lesson_dir=Path(lesson.toml_path).parent if lesson.toml_path else None,
                assistant=assistant,
            )
            elapsed_ms = int((time.time() - t0) * 1000)
            conn.execute(
                "INSERT INTO attempt (session_id, check_id, given, grade, elapsed_ms) "
                "VALUES (?,?,?,?,?)",
                (session_id, f"{sec.id}:{check.id}", given, score, elapsed_ms),
            )
            conn.commit()
            total += 1
            if ok:
                correct += 1
                sounds.play(check.sound_correct)
                ui.print(f"  ✓ correct ({score}/5) — {detail[:120]}")
            else:
                sounds.play(check.sound_incorrect)
                ui.print(f"  ✗ incorrect ({score}/5) — {detail[:200]}")
                if check.hint:
                    sounds.play("hint")
                    ui.print(f"  hint: {check.hint}")
            sounds.play("next_item")
        sounds.play("next_section")

    score_pct = (correct / total * 100.0) if total else 0.0
    conn.execute(
        "UPDATE session SET ended_at=datetime('now'), score=? WHERE id=?",
        (score_pct, session_id),
    )
    conn.commit()
    sounds.play("lesson_complete")
    if correct == total and total > 0:
        sounds.play("streak")
    ui.header(f"Lesson complete — {correct}/{total} ({score_pct:.0f}%)")
    return {"session_id": session_id, "correct": correct, "total": total, "score": score_pct}
