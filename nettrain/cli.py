"""nettrain CLI entry point."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from . import __version__
from . import db as _db
from . import drills as _drills
from . import ingestion as _ingestion
from . import lesson_loader as _ll
from . import runner as _runner
from . import srs as _srs
from . import diagrams as _diagrams
from .assistant.client import AnthropicAssistant, AssistantError
from .config import load_settings, paths
from .sounds import SoundPlayer
from .ui import Screen


def _connect():
    conn = _db.connect()
    _db.migrate(conn)
    return conn


def _bootstrap_lessons(conn) -> None:
    for lesson in _ll.load_all():
        conn.execute(
            "INSERT INTO lesson (slug, title, track, tier, content_hash) VALUES (?,?,?,?,?) "
            "ON CONFLICT(slug) DO UPDATE SET title=excluded.title, track=excluded.track, "
            "tier=excluded.tier, content_hash=excluded.content_hash, "
            "updated_at=datetime('now')",
            (lesson.slug, lesson.title, lesson.track, lesson.tier, lesson.content_hash),
        )
        for c in lesson.cards:
            _srs.upsert_card(conn, id=c.id, deck=c.deck, front=c.front,
                             back=c.back, tags=c.tags)
        for d in lesson.drills:
            _srs.upsert_drill(conn, id=d.id, source_lesson=d.source_lesson,
                              source_check_id=d.source_check,
                              description=d.description, fixtures=d.fixtures)


def cmd_init(args, ctx):
    conn = _connect()
    _bootstrap_lessons(conn)
    ctx["ui"].print(f"nettrain initialized at {paths().state_dir}")
    return 0


def cmd_doctor(args, ctx):
    ui = ctx["ui"]
    ok = True
    ui.header("nettrain doctor")
    p = paths()
    ui.print(f"repo_root         : {p.repo_root}")
    ui.print(f"state_dir         : {p.state_dir}")
    ui.print(f"db                : {p.db_path}  exists={p.db_path.exists()}")

    conn = _connect()
    ver = conn.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1").fetchone()
    ui.print(f"db schema_version : {ver[0] if ver else '?'}")

    n_lessons = conn.execute("SELECT count(*) FROM lesson").fetchone()[0]
    ui.print(f"lessons in db     : {n_lessons}")

    mmdc = shutil.which("mmdc")
    ui.print(f"mmdc              : {mmdc or 'NOT FOUND'}")
    if mmdc is None:
        ok = False

    ffmpeg = shutil.which("ffmpeg")
    ui.print(f"ffmpeg            : {ffmpeg or 'not found (only needed for sound bootstrap)'}")

    sounds = SoundPlayer(ctx["settings"])
    ui.print(f"sound enabled     : {sounds._enabled}; trace={sounds.trace_path}")

    try:
        a = AnthropicAssistant(conn, ctx["settings"])
        mode = a.auth_mode()
        ui.print(f"anthropic auth    : {mode}")
    except AssistantError as e:
        ui.print(f"anthropic auth    : ERROR — {e}")
        ok = False

    submod = p.vendor_dir / "ipspace-blog"
    ui.print(f"ipspace submodule : {submod}  exists={submod.exists()}")

    n_lessons_fs = sum(1 for _ in (p.content_dir / "lessons").glob("*/lesson.toml"))
    ui.print(f"lessons on disk   : {n_lessons_fs}")

    return 0 if ok else 3


def cmd_lessons_list(args, ctx):
    ui = ctx["ui"]
    rows = []
    for L in _ll.load_all():
        if args.track and L.track != args.track:
            continue
        if args.tier and L.tier != args.tier:
            continue
        rows.append((L.slug, L.track, L.tier, L.title))
    ui.table(["slug", "track", "tier", "title"], rows)
    return 0


def cmd_lessons_run(args, ctx):
    # --trace-audio overrides env, --no-sound mutes playback (trace still works).
    settings = ctx["settings"]
    if getattr(args, "trace_audio", None):
        import dataclasses
        settings = dataclasses.replace(settings,
                                       audio_trace_path=args.trace_audio,
                                       sound_enabled=False)
    elif args.no_sound:
        import dataclasses
        settings = dataclasses.replace(settings, sound_enabled=False)
    sounds = SoundPlayer(settings)
    conn = _connect()
    assistant = None
    if not args.assistant_off:
        try:
            assistant = AnthropicAssistant(conn, ctx["settings"])
        except AssistantError:
            assistant = None
    res = _runner.run_lesson(args.slug, ui=ctx["ui"], sounds=sounds,
                             conn=conn, assistant=assistant)
    return 0 if res["total"] == 0 or res["correct"] >= 0 else 1


def cmd_lessons_next(args, ctx):
    """Pick the first lesson whose prereqs are all completed (or has none)."""
    conn = _connect()
    completed = {r[0] for r in conn.execute(
        "SELECT DISTINCT lesson_slug FROM session WHERE score IS NOT NULL AND score >= 70"
    ).fetchall() if r[0]}
    lessons = sorted(_ll.load_all(), key=lambda L: (L.tier, L.track, L.slug))
    if not lessons:
        ctx["ui"].print("no lessons found")
        return 1
    pick = None
    for L in lessons:
        if L.slug in completed:
            continue
        if all(p in completed for p in L.prereqs):
            pick = L
            break
    if pick is None:
        ctx["ui"].print("all lessons completed (or all remaining have unmet prereqs)")
        return 0
    args.slug = pick.slug
    args.no_sound = False
    args.assistant_off = False
    return cmd_lessons_run(args, ctx)


def cmd_drills_due(args, ctx):
    conn = _connect()
    rows = _drills.list_due(conn, limit=50)
    ctx["ui"].table(
        ["id", "lesson", "source_check", "description"],
        [(r["id"], r["source_lesson"], r["source_check_id"], r["description"][:60]) for r in rows],
    )
    return 0


def cmd_drills_run(args, ctx):
    conn = _connect()
    sounds = SoundPlayer(ctx["settings"])
    rows = _drills.list_due(conn, limit=args.limit)
    if not rows:
        ctx["ui"].print("no drills due")
        return 0
    for r in rows:
        ctx["ui"].header(f"drill {r['id']} — {r['source_lesson']}")
        # Show progressive fixture if any
        idx, fixture_text = _srs.advance_drill_fixture(conn, r["id"], on_pass=False)
        if fixture_text:
            ctx["ui"].print(f"  scenario: {fixture_text}")
        ctx["ui"].print(r["description"])
        ans = ctx["ui"].prompt("> ")
        q = 5 if ans.strip() else 2
        _srs.record_drill(conn, r["id"], q)
        if q >= 3:
            _srs.advance_drill_fixture(conn, r["id"], on_pass=True)
        sounds.play("correct" if q >= 3 else "incorrect")
    return 0


def cmd_cards_due(args, ctx):
    conn = _connect()
    rows = _srs.due_cards(conn, deck=args.deck, limit=50)
    ctx["ui"].table(
        ["id", "deck", "front"],
        [(r["id"], r["deck"], r["front"][:80]) for r in rows],
    )
    return 0


def cmd_cards_review(args, ctx):
    conn = _connect()
    sounds = SoundPlayer(ctx["settings"])
    rows = _srs.due_cards(conn, deck=args.deck, limit=args.limit)
    if not rows:
        ctx["ui"].print("no cards due")
        return 0
    for r in rows:
        ctx["ui"].header(f"card {r['id']} ({r['deck']})")
        ctx["ui"].print(r["front"])
        ctx["ui"].prompt("(press enter to reveal) ")
        ctx["ui"].print(r["back"])
        grade = ctx["ui"].prompt("grade 0..5 > ").strip() or "3"
        try:
            q = int(grade)
        except ValueError:
            q = 3
        _srs.record_card(conn, r["id"], q)
        sounds.play("correct" if q >= 3 else "incorrect")
    return 0


def cmd_ask(args, ctx):
    conn = _connect()
    try:
        a = AnthropicAssistant(conn, ctx["settings"])
    except AssistantError as e:
        ctx["ui"].print(f"assistant unavailable: {e}")
        return 2
    try:
        ans = a.ask(args.question)
    except AssistantError as e:
        ctx["ui"].print(f"assistant call failed: {e}")
        return 2
    ctx["ui"].print(ans)
    return 0


def cmd_chat(args, ctx):
    conn = _connect()
    try:
        a = AnthropicAssistant(conn, ctx["settings"])
    except AssistantError as e:
        ctx["ui"].print(f"assistant unavailable: {e}")
        return 2
    ctx["ui"].print("nettrain chat — Ctrl-D to exit")
    while True:
        try:
            q = ctx["ui"].prompt("you> ")
        except EOFError:
            break
        if not q.strip():
            break
        ctx["ui"].print(a.ask(q))
    return 0


def cmd_assistant_modify(args, ctx):
    conn = _connect()
    try:
        a = AnthropicAssistant(conn, ctx["settings"])
    except AssistantError as e:
        ctx["ui"].print(f"assistant unavailable: {e}")
        return 2
    res = a.modify_lesson(args.slug, args.instruction)
    ctx["ui"].print(json.dumps(res, indent=2))
    return 0


def cmd_diagram_render(args, ctx):
    out = _diagrams.render(Path(args.path))
    ctx["ui"].print(str(out))
    return 0


def cmd_diagram_render_all(args, ctx):
    rendered = _diagrams.render_all()
    for r in rendered:
        ctx["ui"].print(str(r))
    return 0


def cmd_sources_reindex(args, ctx):
    conn = _connect()
    counts = _ingestion.reindex_sources(conn)
    ctx["ui"].print(json.dumps(counts, indent=2))
    return 0


def cmd_sources_search(args, ctx):
    conn = _connect()
    rows = _ingestion.search(conn, args.query, limit=args.limit)
    ctx["ui"].table(["slug", "title", "snippet"],
                    [(r["slug"], r["title"], r["snippet"][:80]) for r in rows])
    return 0


def cmd_progress_show(args, ctx):
    conn = _connect()
    out = {}
    for label, sql in (
        ("lessons", "SELECT count(*) FROM lesson"),
        ("cards_total", "SELECT count(*) FROM card"),
        ("cards_due", "SELECT count(*) FROM card WHERE due_at <= datetime('now')"),
        ("drills_total", "SELECT count(*) FROM drill"),
        ("drills_due", "SELECT count(*) FROM drill WHERE due_at <= datetime('now')"),
        ("sessions_today",
         "SELECT count(*) FROM session WHERE date(started_at) = date('now')"),
        ("attempts_today",
         "SELECT count(*) FROM attempt WHERE date(ts) = date('now')"),
    ):
        out[label] = int(conn.execute(sql).fetchone()[0])
    ctx["ui"].print(json.dumps(out, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="nettrain")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init").set_defaults(func=cmd_init)
    sub.add_parser("doctor").set_defaults(func=cmd_doctor)

    lp = sub.add_parser("lessons").add_subparsers(dest="action", required=True)
    lp_list = lp.add_parser("list")
    lp_list.add_argument("--track")
    lp_list.add_argument("--tier", type=int)
    lp_list.set_defaults(func=cmd_lessons_list)
    lp_run = lp.add_parser("run")
    lp_run.add_argument("slug")
    lp_run.add_argument("--no-sound", action="store_true")
    lp_run.add_argument("--assistant-off", action="store_true")
    lp_run.add_argument("--trace-audio", metavar="PATH",
                       help="Log cue names to file instead of playing (also implies --no-sound).")
    lp_run.set_defaults(func=cmd_lessons_run)
    lp.add_parser("next").set_defaults(func=cmd_lessons_next)

    dr = sub.add_parser("drills").add_subparsers(dest="action", required=True)
    dr.add_parser("due").set_defaults(func=cmd_drills_due)
    dr_run = dr.add_parser("run")
    dr_run.add_argument("--limit", type=int, default=5)
    dr_run.set_defaults(func=cmd_drills_run)

    cp = sub.add_parser("cards").add_subparsers(dest="action", required=True)
    cp_due = cp.add_parser("due")
    cp_due.add_argument("--deck")
    cp_due.set_defaults(func=cmd_cards_due)
    cp_rev = cp.add_parser("review")
    cp_rev.add_argument("--deck")
    cp_rev.add_argument("--limit", type=int, default=10)
    cp_rev.set_defaults(func=cmd_cards_review)

    ask = sub.add_parser("ask")
    ask.add_argument("question")
    ask.set_defaults(func=cmd_ask)

    sub.add_parser("chat").set_defaults(func=cmd_chat)

    asst = sub.add_parser("assistant").add_subparsers(dest="action", required=True)
    asst_mod = asst.add_parser("modify")
    asst_mod.add_argument("slug")
    asst_mod.add_argument("instruction")
    asst_mod.set_defaults(func=cmd_assistant_modify)

    diag = sub.add_parser("diagram").add_subparsers(dest="action", required=True)
    diag_r = diag.add_parser("render")
    diag_r.add_argument("path")
    diag_r.set_defaults(func=cmd_diagram_render)
    diag.add_parser("render-all").set_defaults(func=cmd_diagram_render_all)

    src = sub.add_parser("sources").add_subparsers(dest="action", required=True)
    src.add_parser("reindex").set_defaults(func=cmd_sources_reindex)
    src_s = src.add_parser("search")
    src_s.add_argument("query")
    src_s.add_argument("--limit", type=int, default=10)
    src_s.set_defaults(func=cmd_sources_search)

    prog = sub.add_parser("progress").add_subparsers(dest="action", required=True)
    prog.add_parser("show").set_defaults(func=cmd_progress_show)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = load_settings()
    ctx = {"settings": settings, "ui": Screen(settings)}
    try:
        return args.func(args, ctx)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
