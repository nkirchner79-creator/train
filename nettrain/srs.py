"""SM-2 spaced repetition wrapper, used for both cards and drills."""
from __future__ import annotations

import datetime as _dt
from typing import Iterable

try:
    from supermemo2 import SMTwo  # type: ignore
    _HAVE_SM2 = True
except Exception:
    _HAVE_SM2 = False


def _now_iso() -> str:
    return _dt.datetime.utcnow().isoformat(timespec="seconds")


def _due_iso(days: int) -> str:
    return (_dt.datetime.utcnow() + _dt.timedelta(days=max(days, 0))).isoformat(timespec="seconds")


def _sm2_step(ease: float, interval: int, reps: int, q: int) -> tuple[float, int, int, int]:
    """Return (new_ease, new_interval_days, new_reps, days_to_due).

    Falls back to a hand-rolled SM-2 if supermemo2 is unavailable.
    """
    q = max(0, min(5, int(q)))
    if _HAVE_SM2:
        # supermemo2's API: SMTwo.first_review(quality) or .review(quality, ease, interval)
        try:
            if reps == 0:
                r = SMTwo.first_review(q, _now_iso())
            else:
                r = SMTwo(easiness=ease, interval=interval, repetitions=reps,
                          review_datetime=_now_iso()).review(q)
            ease = float(getattr(r, "easiness", ease))
            interval = int(getattr(r, "interval", interval))
            reps = int(getattr(r, "repetitions", reps + 1))
            return ease, interval, reps, interval
        except Exception:
            pass
    # Hand-rolled SM-2
    if q < 3:
        reps = 0
        interval = 1
    else:
        if reps == 0:
            interval = 1
        elif reps == 1:
            interval = 6
        else:
            interval = max(1, round(interval * ease))
        reps += 1
    ease = max(1.3, ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
    return ease, interval, reps, interval


def record_card(conn, card_id: str, q: int) -> None:
    row = conn.execute(
        "SELECT ease, interval, repetitions FROM card WHERE id=?", (card_id,)
    ).fetchone()
    if row is None:
        return
    ease, interval, reps = float(row[0]), int(row[1]), int(row[2])
    new_ease, new_int, new_reps, days = _sm2_step(ease, interval, reps, q)
    conn.execute(
        "UPDATE card SET ease=?, interval=?, repetitions=?, due_at=? WHERE id=?",
        (new_ease, new_int, new_reps, _due_iso(days), card_id),
    )
    conn.commit()


def record_drill(conn, drill_id: str, q: int) -> None:
    row = conn.execute(
        "SELECT ease, interval, repetitions FROM drill WHERE id=?", (drill_id,)
    ).fetchone()
    if row is None:
        return
    ease, interval, reps = float(row[0]), int(row[1]), int(row[2])
    new_ease, new_int, new_reps, days = _sm2_step(ease, interval, reps, q)
    conn.execute(
        "UPDATE drill SET ease=?, interval=?, repetitions=?, due_at=? WHERE id=?",
        (new_ease, new_int, new_reps, _due_iso(days), drill_id),
    )
    conn.commit()


def due_cards(conn, *, deck: str | None = None, limit: int = 20) -> list[dict]:
    sql = "SELECT id, deck, front, back, tags FROM card WHERE due_at <= datetime('now')"
    args: list = []
    if deck:
        sql += " AND deck = ?"
        args.append(deck)
    sql += " ORDER BY due_at ASC LIMIT ?"
    args.append(limit)
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def due_drills(conn, *, limit: int = 20) -> list[dict]:
    sql = ("SELECT id, source_lesson, source_check_id, description "
           "FROM drill WHERE due_at <= datetime('now') ORDER BY due_at ASC LIMIT ?")
    return [dict(r) for r in conn.execute(sql, (limit,)).fetchall()]


def upsert_card(conn, *, id: str, deck: str, front: str, back: str,
                tags: Iterable[str] | None = None) -> None:
    tags_s = ",".join(tags or [])
    conn.execute(
        "INSERT INTO card (id, deck, front, back, tags) VALUES (?,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET deck=excluded.deck, front=excluded.front, "
        "back=excluded.back, tags=excluded.tags",
        (id, deck, front, back, tags_s),
    )
    conn.commit()


def upsert_drill(conn, *, id: str, source_lesson: str, source_check_id: str,
                 description: str = "", fixtures: list[str] | None = None) -> None:
    import json as _json
    fxj = _json.dumps(list(fixtures or []))
    conn.execute(
        "INSERT INTO drill (id, source_lesson, source_check_id, description, fixtures_json) "
        "VALUES (?,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET source_lesson=excluded.source_lesson, "
        "source_check_id=excluded.source_check_id, description=excluded.description, "
        "fixtures_json=excluded.fixtures_json",
        (id, source_lesson, source_check_id, description, fxj),
    )
    conn.commit()


def advance_drill_fixture(conn, drill_id: str, *, on_pass: bool) -> tuple[int, str | None]:
    """Progressive fixture cycling: advance index on pass, hold on fail.

    Returns (new_index, current_fixture_text or None).
    """
    import json as _json
    row = conn.execute(
        "SELECT fixture_index, fixtures_json FROM drill WHERE id=?", (drill_id,)
    ).fetchone()
    if row is None:
        return 0, None
    idx = int(row[0])
    fixtures = _json.loads(row[1] or "[]")
    if not fixtures:
        return idx, None
    current = fixtures[idx % len(fixtures)]
    if on_pass:
        idx = (idx + 1) % len(fixtures)
        conn.execute("UPDATE drill SET fixture_index=? WHERE id=?", (idx, drill_id))
        conn.commit()
    return idx, current
