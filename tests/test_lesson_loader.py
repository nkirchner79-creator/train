from nettrain import lesson_loader


def test_load_all_returns_5():
    lessons = lesson_loader.load_all()
    slugs = [L.slug for L in lessons]
    for required in (
        "01-netmiko-connect-read",
        "02-textfsm-structured-output",
        "03-jinja2-render-and-push",
        "04-nornir-inventory",
        "05-sdwan-omp-tloc-fundamentals",
    ):
        assert required in slugs, f"missing lesson {required}"


def test_lesson_01_shape():
    L = lesson_loader.load_one("01-netmiko-connect-read")
    assert L.track == "netauto" and L.tier == 1
    assert len(L.sections) >= 2
    assert len(L.cards) >= 4
    assert any(c.kind == "mcq" for s in L.sections for c in s.checks)


def test_lesson_05_has_12_cards():
    L = lesson_loader.load_one("05-sdwan-omp-tloc-fundamentals")
    assert len(L.cards) >= 12
