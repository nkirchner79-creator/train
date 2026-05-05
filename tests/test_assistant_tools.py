from nettrain.assistant import tools as _tools


def test_list_progress_no_db():
    res = _tools.dispatch("list_progress", {}, db_conn=None)
    assert res["ok"] is False


def test_list_progress_with_db(tmp_db):
    res = _tools.dispatch("list_progress", {}, db_conn=tmp_db)
    assert res["ok"] is True
    assert "progress" in res
    assert res["progress"]["lessons"] == 0


def test_unknown_tool():
    res = _tools.dispatch("nope", {})
    assert res["ok"] is False
