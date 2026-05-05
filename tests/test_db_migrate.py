def test_migrate_creates_schema(tmp_db):
    rows = tmp_db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    names = {r[0] for r in rows}
    for required in ("lesson", "session", "attempt", "card", "drill",
                     "source_doc", "conversation", "schema_version"):
        assert required in names, f"missing table {required}"


def test_migrate_idempotent(tmp_db):
    from nettrain import db as _db
    v1 = _db.migrate(tmp_db)
    v2 = _db.migrate(tmp_db)
    assert v1 == v2 == 1
