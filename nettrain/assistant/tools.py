"""Tool definitions + dispatch for the embedded assistant."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

import tomllib

from ..config import paths
from ..lesson_loader import load_one
from ..diagrams import render_inline, DiagramError


TOOLS = [
    {
        "name": "read_lesson",
        "description": "Read a lesson's TOML and body markdown by slug.",
        "input_schema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}},
            "required": ["slug"],
        },
    },
    {
        "name": "write_lesson",
        "description": "Atomically replace a lesson file. file is 'lesson.toml' or 'body.md'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
                "file": {"type": "string", "enum": ["lesson.toml", "body.md"]},
                "content": {"type": "string"},
            },
            "required": ["slug", "file", "content"],
        },
    },
    {
        "name": "generate_exercise",
        "description": "Append a card to a lesson. Card lives in the lesson's TOML; specify deck name to land it in a cross-lesson deck (e.g. 'interview-quickfire'); defaults to slug.",
        "input_schema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
                "front": {"type": "string"},
                "back": {"type": "string"},
                "deck": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["slug", "front", "back"],
        },
    },
    {
        "name": "render_diagram",
        "description": "Render mermaid text to SVG. Returns the file path.",
        "input_schema": {
            "type": "object",
            "properties": {"mmd_text": {"type": "string"}},
            "required": ["mmd_text"],
        },
    },
    {
        "name": "search_sources",
        "description": "FTS5 search over ingested source docs.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "list_progress",
        "description": "Return JSON snapshot of current progress (counts and dues).",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "validate_lesson",
        "description": "Validate a lesson's TOML semantics — schema, cross-refs, anchors, drill source_check resolution. Returns list of violations.",
        "input_schema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}},
            "required": ["slug"],
        },
    },
]


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp, path)
    finally:
        if Path(tmp).exists():
            try:
                Path(tmp).unlink()
            except OSError:
                pass


def _read_lesson(slug: str) -> dict[str, Any]:
    base = paths().content_dir / "lessons" / slug
    toml_p = base / "lesson.toml"
    body_p = base / "body.md"
    return {
        "slug": slug,
        "lesson_toml": toml_p.read_text(encoding="utf-8") if toml_p.exists() else None,
        "body_md": body_p.read_text(encoding="utf-8") if body_p.exists() else None,
    }


def _write_lesson(slug: str, file: str, content: str) -> dict[str, Any]:
    if file not in ("lesson.toml", "body.md"):
        return {"ok": False, "error": "invalid file"}
    target = paths().content_dir / "lessons" / slug / file
    if file == "lesson.toml":
        try:
            tomllib.loads(content)
        except Exception as e:
            return {"ok": False, "error": f"invalid TOML: {e}"}
    _atomic_write(target, content)
    return {"ok": True, "path": str(target), "bytes": len(content.encode("utf-8"))}


def _generate_exercise(slug: str, front: str, back: str,
                       deck: str | None = None,
                       tags: list[str] | None = None) -> dict[str, Any]:
    import uuid
    target = paths().content_dir / "lessons" / slug / "lesson.toml"
    if not target.exists():
        return {"ok": False, "error": f"lesson {slug!r} not found"}
    if '"""' in front or '"""' in back:
        return {"ok": False,
                "error": "front/back cannot contain triple-quote sequences (would corrupt TOML)"}
    deck_name = deck or slug
    existing = target.read_text(encoding="utf-8")
    new_id = f"auto-{uuid.uuid4().hex[:10]}"
    block = (f'\n[[cards]]\nid = "{new_id}"\ndeck = "{deck_name}"\n'
             f'front = """{front}"""\nback = """{back}"""\n')
    if tags:
        block += "tags = " + json.dumps(tags) + "\n"
    _atomic_write(target, existing + block)
    return {"ok": True, "card_id": new_id, "lesson": slug,
            "deck": deck_name, "path": str(target)}


def _render_diagram(mmd_text: str) -> dict[str, Any]:
    try:
        out = render_inline(mmd_text)
        return {"ok": True, "path": str(out), "bytes": out.stat().st_size}
    except DiagramError as e:
        return {"ok": False, "error": str(e)}


def _search_sources(query: str, limit: int, db_conn) -> dict[str, Any]:
    if db_conn is None:
        return {"ok": False, "error": "no db"}
    try:
        rows = db_conn.execute(
            "SELECT slug, title, snippet(source_doc_fts, 1, '[', ']', '...', 20) "
            "FROM source_doc JOIN source_doc_fts ON source_doc.id = source_doc_fts.rowid "
            "WHERE source_doc_fts MATCH ? LIMIT ?",
            (query, limit),
        ).fetchall()
    except Exception:
        rows = db_conn.execute(
            "SELECT slug, title, substr(body, 1, 200) FROM source_doc "
            "WHERE body LIKE ? OR title LIKE ? LIMIT ?",
            (f"%{query}%", f"%{query}%", limit),
        ).fetchall()
    return {"ok": True, "results": [
        {"slug": r[0], "title": r[1], "snippet": r[2]} for r in rows
    ]}


def _validate_lesson(slug: str) -> dict[str, Any]:
    """Schema + cross-reference + anchor validation. Returns violations list."""
    base = paths().content_dir / "lessons" / slug
    toml_p = base / "lesson.toml"
    body_p = base / "body.md"
    violations: list[str] = []
    if not toml_p.exists():
        return {"ok": False, "error": f"missing {toml_p}", "violations": ["lesson.toml absent"]}
    try:
        data = tomllib.loads(toml_p.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "error": f"TOML parse: {e}", "violations": [str(e)]}
    for k in ("slug", "title", "track", "tier"):
        if k not in data:
            violations.append(f"missing required field: {k}")
    if data.get("track") not in (None, "netauto", "sdwan"):
        violations.append(f"track must be netauto|sdwan, got {data.get('track')!r}")
    if data.get("tier") is not None and not (1 <= int(data["tier"]) <= 4):
        violations.append(f"tier out of range: {data['tier']}")
    body_text = body_p.read_text(encoding="utf-8") if body_p.exists() else ""
    declared_slug = data.get("slug")
    if declared_slug and declared_slug != slug:
        violations.append(f"slug mismatch: TOML says {declared_slug!r}, dirname is {slug!r}")
    section_ids: set[str] = set()
    section_check_ids: set[str] = set()
    for s in data.get("sections", []) or []:
        if "id" not in s or "title" not in s:
            violations.append("section missing id/title")
            continue
        if s["id"] in section_ids:
            violations.append(f"duplicate section id: {s['id']!r}")
        section_ids.add(s["id"])
        anchor = s.get("body_anchor")
        if anchor and body_text and anchor not in body_text:
            violations.append(f"section {s['id']!r} body_anchor {anchor!r} not found in body.md")
        local_check_ids: set[str] = set()
        for c in s.get("checks", []) or []:
            if "id" not in c or "kind" not in c:
                violations.append(f"check in section {s.get('id')} missing id/kind")
                continue
            if c["id"] in local_check_ids:
                violations.append(f"duplicate check id in section {s['id']!r}: {c['id']!r}")
            local_check_ids.add(c["id"])
            if c["kind"] not in ("mcq", "short", "regex", "pytest", "llm"):
                violations.append(f"unknown check kind {c['kind']!r}")
            section_check_ids.add(f"{s['id']}:{c['id']}")
    card_ids: set[str] = set()
    for c in data.get("cards", []) or []:
        cid = str(c.get("id", ""))
        if cid in card_ids:
            violations.append(f"duplicate card id: {cid}")
        card_ids.add(cid)
        if not c.get("front") or not c.get("back"):
            violations.append(f"card {cid} missing front/back")
        if not str(c.get("deck", "")).strip():
            violations.append(f"card {cid} has empty deck")
    for d in data.get("drills", []) or []:
        sc = d.get("source_check", "")
        if sc and sc not in section_check_ids:
            violations.append(f"drill {d.get('id')} source_check {sc!r} does not resolve")
        fxs = d.get("fixtures") or []
        if fxs and len(fxs) < 2:
            violations.append(
                f"drill {d.get('id')} declares fixtures but only {len(fxs)}; need >=2 for parameterization"
            )
        if len(fxs) != len(set(fxs)):
            violations.append(f"drill {d.get('id')} has duplicate fixture text")
        for fx in fxs:
            if not str(fx).strip():
                violations.append(f"drill {d.get('id')} has empty fixture")
    # prereq slugs must exist on disk
    lessons_root = paths().content_dir / "lessons"
    for pre in data.get("prereqs", []) or []:
        if not (lessons_root / pre / "lesson.toml").exists():
            violations.append(f"prereq lesson {pre!r} does not exist on disk")
    return {"ok": not violations, "violations": violations,
            "section_check_count": len(section_check_ids),
            "card_count": len(card_ids)}


def _list_progress(db_conn) -> dict[str, Any]:
    if db_conn is None:
        return {"ok": False, "error": "no db"}
    out = {}
    for label, sql in (
        ("lessons", "SELECT count(*) FROM lesson"),
        ("cards_total", "SELECT count(*) FROM card"),
        ("cards_due", "SELECT count(*) FROM card WHERE due_at <= datetime('now')"),
        ("drills_total", "SELECT count(*) FROM drill"),
        ("drills_due", "SELECT count(*) FROM drill WHERE due_at <= datetime('now')"),
        ("sessions_today",
         "SELECT count(*) FROM session WHERE date(started_at) = date('now')"),
    ):
        try:
            out[label] = int(db_conn.execute(sql).fetchone()[0])
        except Exception:
            out[label] = None
    return {"ok": True, "progress": out}


def dispatch(name: str, args: dict, *, db_conn=None) -> dict[str, Any]:
    if name == "read_lesson":
        return _read_lesson(args["slug"])
    if name == "write_lesson":
        return _write_lesson(args["slug"], args["file"], args["content"])
    if name == "generate_exercise":
        return _generate_exercise(args["slug"], args["front"], args["back"],
                                   args.get("tags"))
    if name == "render_diagram":
        return _render_diagram(args["mmd_text"])
    if name == "search_sources":
        return _search_sources(args["query"], int(args.get("limit", 5)), db_conn)
    if name == "list_progress":
        return _list_progress(db_conn)
    if name == "validate_lesson":
        return _validate_lesson(args["slug"])
    return {"ok": False, "error": f"unknown tool {name}"}
