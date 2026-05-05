"""Integration test: drive lesson 01 end-to-end with pre-fed answers.

Marked `walkthrough` so it doesn't run on every `pytest -q`. Touches FS state
under ~/.nettrain/ and shells out to mmdc for diagram rendering.

Run: pytest -m walkthrough tests/test_lesson_walkthrough.py
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest


pytestmark = pytest.mark.walkthrough


ANSWERS = "SSH\ndevice_type\ncisco_ios\nto disable paging\n"


def test_lesson_01_walkthrough(tmp_path):
    env = os.environ.copy()
    env["NETTRAIN_NO_COLOR"] = "1"
    env["NETTRAIN_AUDIO_TRACE"] = str(tmp_path / "audio.trace")

    proc = subprocess.run(
        [sys.executable, "-m", "nettrain.cli", "lessons", "run",
         "01-netmiko-connect-read", "--no-sound", "--assistant-off"],
        input=ANSWERS, text=True, capture_output=True, env=env, timeout=120,
    )
    assert proc.returncode == 0, f"lesson run exit={proc.returncode}\n{proc.stderr}"
    assert "Lesson complete" in proc.stdout, "lesson did not complete normally"

    # All 4 checks should grade correctly enough that the session is recorded
    import sqlite3
    db = os.path.expanduser("~/.nettrain/progress.db")
    con = sqlite3.connect(db)
    score, attempts = con.execute(
        "SELECT score, (SELECT count(*) FROM attempt WHERE session_id=session.id) "
        "FROM session ORDER BY id DESC LIMIT 1"
    ).fetchone()
    con.close()
    assert attempts == 4, f"expected 4 attempts, got {attempts}"
    assert score is not None and score >= 70, f"session score {score} below 70"

    # Audio trace should have logged at least 4 cue events (one per check minimum)
    trace = (tmp_path / "audio.trace").read_text(encoding="utf-8")
    assert trace.count("\n") >= 4, f"audio trace short: {trace!r}"
    assert "lesson_complete" in trace, "lesson_complete cue not logged"
