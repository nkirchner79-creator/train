"""Runner integration test using a stub UI that pre-feeds answers."""
from collections import deque

from nettrain import runner


class FakeUI:
    def __init__(self, answers):
        self.answers = deque(answers)
        self.lines = []

    def print(self, msg=""): self.lines.append(msg)
    def header(self, msg): self.lines.append(f"== {msg} ==")
    def markdown(self, md): self.lines.append(md)
    def table(self, cols, rows): pass
    def prompt(self, *a, **kw):
        return self.answers.popleft() if self.answers else ""


class FakeSounds:
    def __init__(self): self.played = []
    def play(self, name): self.played.append(name)


def test_runner_records_attempts(tmp_db):
    ui = FakeUI(answers=["SSH", "device_type", "cisco_ios", "to disable paging so output isn't paused with --More--"])
    sounds = FakeSounds()
    res = runner.run_lesson("01-netmiko-connect-read",
                            ui=ui, sounds=sounds, conn=tmp_db, assistant=None)
    assert res["total"] == 4
    assert res["correct"] >= 3  # forgiving — short-answer normalization
    assert "correct" in sounds.played
    assert "lesson_complete" in sounds.played
