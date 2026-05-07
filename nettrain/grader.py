"""Grade an answer against a Check definition.

Returns a tuple (correct, score_0to5, detail).
- mcq / short / regex: deterministic
- pytest: runs the named test, marks correct iff pytest exits 0
- llm: defers to assistant rubric grading (caller passes 'assistant' kwarg)
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .models import Check


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def grade(check: Check, given: str, *, lesson_dir: Path | None = None,
          assistant=None) -> tuple[bool, int, str]:
    g = (given or "").strip()
    k = check.kind
    if k == "mcq":
        expected = _norm(check.answer or "")
        ok = _norm(g) == expected
        if not ok and check.choices and g.isdigit():
            idx = int(g) - 1
            if 0 <= idx < len(check.choices):
                ok = _norm(check.choices[idx]) == expected
        return ok, (5 if ok else 1), "match" if ok else f"expected {check.answer!r}"
    if k == "short":
        if not check.answer:
            return False, 0, "no answer key configured"
        ok = _norm(g) == _norm(check.answer)
        return ok, (5 if ok else 2), "exact match" if ok else "differs"
    if k == "regex":
        if not check.pattern:
            return False, 0, "no regex pattern"
        ok = re.search(check.pattern, g, re.IGNORECASE | re.MULTILINE) is not None
        return ok, (5 if ok else 1), "regex matched" if ok else "no match"
    if k == "pytest":
        if not check.file or lesson_dir is None:
            return False, 0, "pytest spec missing"
        target = check.file
        cmd = ["pytest", "-q", target]
        try:
            r = subprocess.run(cmd, cwd=str(lesson_dir), capture_output=True,
                               text=True, timeout=120)
            ok = r.returncode == 0
            return ok, (5 if ok else 1), (r.stdout[-300:] or r.stderr[-300:])
        except FileNotFoundError:
            return False, 0, "pytest not installed"
        except subprocess.TimeoutExpired:
            return False, 0, "pytest timeout"
    if k == "llm":
        if assistant is None:
            return False, 0, "llm grading requires assistant"
        try:
            score, detail = assistant.grade_rubric(check, g)
            ok = score >= 3
            return ok, int(score), detail
        except Exception as e:
            return False, 0, f"assistant grade failed: {e}"
    return False, 0, f"unknown check kind {k!r}"
