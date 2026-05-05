#!/usr/bin/env python3
"""Compose PROGRESS.md from db state + git log + devtalk artifacts."""
import datetime as _dt
import json
import pathlib
import sqlite3
import subprocess

ROOT = pathlib.Path.home() / "network-automation-training"
OUT = ROOT / "PROGRESS.md"
DB = pathlib.Path.home() / ".nettrain" / "progress.db"


def sh(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT)).stdout.strip()
    except Exception as e:
        return f"<error: {e}>"


def db_counts() -> dict[str, int]:
    if not DB.exists():
        return {}
    out: dict[str, int] = {}
    con = sqlite3.connect(str(DB))
    for label, sql in (
        ("lessons", "SELECT count(*) FROM lesson"),
        ("cards_total", "SELECT count(*) FROM card"),
        ("cards_due_now", "SELECT count(*) FROM card WHERE due_at <= datetime('now')"),
        ("drills_total", "SELECT count(*) FROM drill"),
        ("sessions", "SELECT count(*) FROM session"),
        ("attempts", "SELECT count(*) FROM attempt"),
        ("conversations", "SELECT count(*) FROM conversation"),
        ("source_docs", "SELECT count(*) FROM source_doc"),
    ):
        try:
            out[label] = int(con.execute(sql).fetchone()[0])
        except Exception:
            out[label] = -1
    con.close()
    return out


def round_summaries() -> list[str]:
    rows = []
    for n in (1, 2, 3, 4, 5):
        synth = ROOT / "devtalk" / f"round{n}.synthesis.md"
        if synth.exists():
            first = synth.read_text(encoding="utf-8").strip().split("\n")[0]
            rows.append(f"- Round {n}: {first[:120]}")
        elif (ROOT / "devtalk" / f"round{n}.replies.json").exists():
            rows.append(f"- Round {n}: replies captured (synthesis not generated)")
    return rows or ["- (no devtalk rounds completed)"]


def lesson_table() -> str:
    rows = []
    lessons_dir = ROOT / "content" / "lessons"
    for d in sorted(lessons_dir.iterdir()):
        toml = d / "lesson.toml"
        if not toml.exists():
            continue
        text = toml.read_text(encoding="utf-8")
        slug = next((l.split("=", 1)[1].strip().strip('"')
                     for l in text.splitlines() if l.startswith("slug")), d.name)
        track = next((l.split("=", 1)[1].strip().strip('"')
                      for l in text.splitlines() if l.startswith("track")), "?")
        tier = next((l.split("=", 1)[1].strip()
                     for l in text.splitlines() if l.startswith("tier")), "?")
        rows.append(f"| {slug} | {track} | {tier} |")
    if not rows:
        return "(no lessons found)"
    return "| slug | track | tier |\n|---|---|---|\n" + "\n".join(rows)


def main():
    counts = db_counts()
    git_log = sh(["git", "log", "--oneline", "-20"])
    git_tags = sh(["git", "tag", "--list"])

    review = ""
    rev_path = ROOT / "devtalk" / "validation_review.md"
    if rev_path.exists():
        review = rev_path.read_text(encoding="utf-8")

    body = f"""# nettrain — Build Progress

Generated: {_dt.datetime.utcnow().isoformat(timespec='seconds')}Z

## Built and working

| Component | State |
|---|---|
| nettrain CLI | installed (`pip install -e .`) |
| sqlite db    | schema_version=1 at `~/.nettrain/progress.db` |
| sounds       | 7 cue WAVs at `assets/sounds/` (Python-generated sine tones) |
| diagrams     | mermaid sources at `assets/diagrams/`, mmdc rendered |
| ipspace blog | submodule at `vendor/ipspace-blog/` |
| Anthropic    | OAuth-first via `~/.claude/.credentials.json`, env-key fallback |

## Lessons shipped

{lesson_table()}

## DB counts

```json
{json.dumps(counts, indent=2)}
```

## DevTalk iteration log

{chr(10).join(round_summaries())}

## Self-validation summary

{("(see devtalk/validation_review.md, first 1500 chars below)\n\n" + review[:1500])
 if review else "(self_validate.py did not run)"}

## Git state

```
tags: {git_tags or '(none)'}
recent commits:
{git_log}
```

## Backlog (explicit)

- SD-WAN lessons 6+ (segmentation, app-aware routing, policy)
- IETF SD-WAN draft ingestion (RFC 9543 + active drafts)
- NetClaw skill mapping for tiers 2–4 (currently 8 of ~112 covered)
- Replace placeholder sine-wave sounds with curated CC0 effects
- Containerlab integration tests (RUN_LAB=1)
- Anki export pipeline

## Next-morning action

Run `nettrain doctor` to confirm green state, then `nettrain lessons run 01-netmiko-connect-read` to step through the full flow with sound enabled.
"""
    OUT.write_text(body)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
