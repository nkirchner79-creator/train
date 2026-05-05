"""Ingest external source corpora into source_doc + source_doc_fts."""
from __future__ import annotations

from pathlib import Path

import frontmatter

from .config import paths


def _ingest_dir(conn, source: str, root: Path) -> int:
    if not root.exists():
        return 0
    n = 0
    for f in root.rglob("*.md"):
        try:
            post = frontmatter.load(str(f))
        except Exception:
            continue
        meta = post.metadata or {}
        slug = f"{source}:{f.stem}"
        title = meta.get("title") or f.stem
        published = meta.get("date") or meta.get("published_at")
        published_s = str(published) if published is not None else None
        tags = meta.get("tags") or []
        body = post.content or ""
        conn.execute(
            "INSERT INTO source_doc (source, slug, title, published_at, repo_path, "
            "canonical_url, tags_json, body) VALUES (?,?,?,?,?,?,?,?) "
            "ON CONFLICT(slug) DO UPDATE SET title=excluded.title, "
            "published_at=excluded.published_at, body=excluded.body, "
            "tags_json=excluded.tags_json",
            (source, slug, title, published_s, str(f), None,
             ",".join(tags) if isinstance(tags, list) else str(tags), body),
        )
        n += 1
    conn.commit()
    return n


def reindex_sources(conn) -> dict[str, int]:
    p = paths()
    counts: dict[str, int] = {}
    counts["ipspace"] = _ingest_dir(conn, "ipspace", p.vendor_dir / "ipspace-blog")
    # Try to populate FTS5 if available
    try:
        conn.execute("INSERT INTO source_doc_fts(source_doc_fts) VALUES('rebuild')")
        conn.commit()
    except Exception:
        pass
    return counts


def search(conn, query: str, *, limit: int = 10) -> list[dict]:
    try:
        rows = conn.execute(
            "SELECT slug, title, snippet(source_doc_fts, 1, '[', ']', '...', 20) "
            "FROM source_doc JOIN source_doc_fts ON source_doc.id = source_doc_fts.rowid "
            "WHERE source_doc_fts MATCH ? LIMIT ?",
            (query, limit),
        ).fetchall()
    except Exception:
        rows = conn.execute(
            "SELECT slug, title, substr(body, 1, 240) FROM source_doc "
            "WHERE body LIKE ? OR title LIKE ? LIMIT ?",
            (f"%{query}%", f"%{query}%", limit),
        ).fetchall()
    return [{"slug": r[0], "title": r[1], "snippet": r[2]} for r in rows]
