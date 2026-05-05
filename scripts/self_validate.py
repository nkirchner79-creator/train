#!/usr/bin/env python3
"""Drive nettrain end-to-end as a learner; emit a structured review for DevTalk."""
import json
import os
import pathlib
import sqlite3
import subprocess
import sys
import textwrap
import time

LESSON = "01-netmiko-connect-read"
ROOT = pathlib.Path.home() / "network-automation-training"
OUT = ROOT / "devtalk" / "validation_review.md"
OUT.parent.mkdir(parents=True, exist_ok=True)

ANSWERS = textwrap.dedent("""\
    SSH
    device_type
    cisco_ios
    to disable paging so output isn't paused with --More--
""")

env = os.environ.copy()
env["NETTRAIN_AUDIO_TRACE"] = str(ROOT / "devtalk" / "audio_trace.log")
env["NETTRAIN_NO_COLOR"] = "1"
# Clear any stale trace from a prior run so the report shows just this run.
trace_path = pathlib.Path(env["NETTRAIN_AUDIO_TRACE"])
if trace_path.exists():
    trace_path.unlink()

t0 = time.time()
proc = subprocess.run(
    ["nettrain", "lessons", "run", LESSON, "--no-sound"],
    input=ANSWERS, text=True, capture_output=True, env=env, timeout=600,
)
elapsed = time.time() - t0

state_db = pathlib.Path.home() / ".nettrain" / "progress.db"
attempts = []
score_row = None
if state_db.exists():
    con = sqlite3.connect(str(state_db))
    try:
        attempts = con.execute(
            "SELECT check_id, grade, elapsed_ms FROM attempt "
            "WHERE session_id=(SELECT id FROM session ORDER BY id DESC LIMIT 1) "
            "ORDER BY id"
        ).fetchall()
        score_row = con.execute(
            "SELECT score FROM session ORDER BY id DESC LIMIT 1"
        ).fetchone()
    except Exception:
        pass
    con.close()

audio_log_path = ROOT / "devtalk" / "audio_trace.log"
audio_log = audio_log_path.read_text() if audio_log_path.exists() else ""

ask_t0 = time.time()
ask = subprocess.run(
    ["nettrain", "ask", "What does Netmiko's send_config_set return?"],
    capture_output=True, text=True, timeout=180,
)
ask_elapsed = time.time() - ask_t0

diag = subprocess.run(
    ["nettrain", "diagram", "render", "assets/diagrams/01-netmiko-flow.mmd"],
    capture_output=True, text=True, timeout=120, cwd=str(ROOT),
)

attempts_table = "\n".join(
    f"| {c[0]} | {c[1]} | {c[2]} |" for c in attempts
) or "| (none) | | |"

report = f"""# Self-Validation Review — Lesson `{LESSON}`

## Walkthrough outcome
- exit_code: {proc.returncode}
- elapsed_seconds: {elapsed:.1f}
- session_score: {score_row[0] if score_row else 'NULL'}
- attempts_recorded: {len(attempts)}

## Per-check breakdown
| check_id | grade (0-5) | elapsed_ms |
|---|---|---|
{attempts_table}

## Audio cue firings (from NETTRAIN_AUDIO_TRACE)
```
{audio_log[:2000] or "(empty — sound module did not log; possible bug)"}
```

## Embedded assistant probe
- query: "What does Netmiko's send_config_set return?"
- elapsed_seconds: {ask_elapsed:.1f}
- exit_code: {ask.returncode}
- response_first_400_chars:
```
{(ask.stdout or '')[:400]}
```
- stderr_tail:
```
{(ask.stderr or '')[-300:]}
```

## Diagram render probe
- file: assets/diagrams/01-netmiko-flow.mmd
- exit_code: {diag.returncode}
- stdout_tail:
```
{(diag.stdout or '')[-300:]}
```
- stderr_tail:
```
{(diag.stderr or '')[-300:]}
```

## stdout from lesson run (last 2 KB)
```
{proc.stdout[-2000:]}
```

## stderr from lesson run (last 1 KB, if any)
```
{proc.stderr[-1000:] if proc.stderr else "(empty)"}
```

## Friction & gaps observed (for DevTalk Round 5 to react to)

- [ ] UI clarity — was each prompt obvious without context?
- [ ] Sound mapping — did the right cue fire for each branch?
- [ ] Diagram visibility — could a learner find the rendered SVG?
- [ ] Assistant utility — was the answer correct and grounded?
- [ ] Content gaps — places where the lesson required guessing
- [ ] Pacing — any section too short / too long / out of order

## Asks for DevTalk Round 5 (validation)

1. Read this review; what's the single highest-leverage fix?
2. For each friction item, agree / disagree / different framing?
3. Should the validation walkthrough itself become a permanent test (`tests/test_lesson_walkthrough.py`)?
"""
OUT.write_text(report)
print(f"validation review saved → {OUT}")
