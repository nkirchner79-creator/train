from nettrain.grader import grade
from nettrain.models import Check


def test_mcq_correct():
    c = Check(id="1", kind="mcq", prompt="Q", choices=["a", "b"], answer="a")
    ok, score, _ = grade(c, "a")
    assert ok and score == 5


def test_mcq_incorrect():
    c = Check(id="1", kind="mcq", prompt="Q", answer="a")
    ok, score, _ = grade(c, "b")
    assert not ok and score == 1


def test_short_match_case_insensitive():
    c = Check(id="1", kind="short", prompt="Q", answer="device_type")
    ok, _, _ = grade(c, "DEVICE_TYPE")
    assert ok


def test_regex_match():
    c = Check(id="1", kind="regex", prompt="Q", pattern="^cisco_(ios|xe)$")
    ok, _, _ = grade(c, "cisco_ios")
    assert ok


def test_regex_no_match():
    c = Check(id="1", kind="regex", prompt="Q", pattern="^cisco_(ios|xe)$")
    ok, _, _ = grade(c, "junos")
    assert not ok
