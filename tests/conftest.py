"""Test fixtures for nettrain."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def tmp_db(tmp_path):
    from nettrain import db as _db
    p = tmp_path / "progress.db"
    conn = _db.connect(p)
    _db.migrate(conn)
    return conn


@pytest.fixture
def fake_device():
    class FakeDevice:
        def __init__(self, **kw):
            self.kw = kw
            self.canned = {
                "show version": "Cisco IOS Software, Version 16.9.4",
                "show ip int brief": "GigabitEthernet0/0  10.0.0.1  YES NVRAM up up",
            }

        def __enter__(self): return self
        def __exit__(self, *a): return False
        def send_command(self, cmd, **kw):
            return self.canned.get(cmd.strip(), "")
        def disconnect(self): pass

    return FakeDevice


@pytest.fixture
def assistant_no_network(monkeypatch):
    """Stub the Anthropic SDK so AnthropicAssistant.ask returns canned text."""
    import nettrain.assistant.client as _c

    class FakeAnthropic:
        def __init__(self, **kw): pass

        @property
        def messages(self):
            class M:
                def create(self, **kw):
                    out = MagicMock()
                    block = MagicMock()
                    block.type = "text"
                    block.text = "[fake response]"
                    out.content = [block]
                    out.stop_reason = "end_turn"
                    return out
            return M()

    fake_mod = MagicMock()
    fake_mod.Anthropic = FakeAnthropic
    monkeypatch.setattr(_c, "_read_oauth_token", lambda: None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    import sys
    sys.modules["anthropic"] = fake_mod
    return fake_mod


@pytest.fixture
def mmdc_stub(monkeypatch):
    import nettrain.diagrams as _d
    monkeypatch.setattr(_d, "_mmdc_path", lambda: "/usr/bin/true")

    def fake_run(cmd, **kw):
        out_idx = cmd.index("-o") + 1
        Path(cmd[out_idx]).write_text("<svg></svg>")
        return MagicMock(returncode=0, stderr=b"", stdout=b"")
    import subprocess
    monkeypatch.setattr(subprocess, "run", fake_run)
    return fake_run
