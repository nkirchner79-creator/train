from nettrain import srs


def test_upsert_and_due(tmp_db):
    srs.upsert_card(tmp_db, id="c1", deck="d1", front="Q?", back="A.", tags=["t"])
    due = srs.due_cards(tmp_db, deck="d1", limit=10)
    assert len(due) == 1
    assert due[0]["front"] == "Q?"


def test_record_high_quality_increases_interval(tmp_db):
    srs.upsert_card(tmp_db, id="c1", deck="d1", front="Q?", back="A.")
    for _ in range(3):
        srs.record_card(tmp_db, "c1", q=5)
    row = tmp_db.execute("SELECT interval, repetitions FROM card WHERE id='c1'").fetchone()
    assert row[0] >= 1
    assert row[1] >= 1


def test_record_low_quality_resets(tmp_db):
    srs.upsert_card(tmp_db, id="c1", deck="d1", front="Q?", back="A.")
    srs.record_card(tmp_db, "c1", q=5)
    srs.record_card(tmp_db, "c1", q=1)
    row = tmp_db.execute("SELECT repetitions FROM card WHERE id='c1'").fetchone()
    assert row[0] == 0
