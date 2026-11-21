"""LLM akışı sırasında heartbeat atılmalı; yoksa guard uzun cevabı 'takıldı' sanıp süreci öldürür."""
import json

import agent.client as C
from agent import heartbeat


class _FakeStream:
    def __init__(self, lines):
        self.lines = lines

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass

    def iter_lines(self):
        yield from self.lines


def _client():
    c = C.DeepSeekClient.__new__(C.DeepSeekClient)
    c.session_id = "s"
    c.headers = {}
    c._pow_challenge = lambda *a, **k: {}
    c._solve_pow = lambda ch: "x"
    c.create_session = lambda: "s"
    c.get_last_message_id = lambda: 0
    return c


def test_akis_satir_basina_heartbeat(monkeypatch):
    lines = ['data: ' + json.dumps({"type": "thinking"})] * 5 + \
            ['data: ' + json.dumps({"v": "merhaba"})]
    beats = []
    monkeypatch.setattr(heartbeat, "beat", lambda: beats.append(1))
    monkeypatch.setattr(C.httpx, "stream", lambda *a, **k: _FakeStream(lines))
    monkeypatch.setattr(C.httpx, "get", lambda *a, **k: type("R", (), {"status_code": 200})())
    out = "".join(_client().complete("selam"))
    assert out == "merhaba"
    assert len(beats) >= len(lines)  # thinking satırları da sayılır


def test_sleep_beating_heartbeat_atar(monkeypatch):
    beats = []
    monkeypatch.setattr(heartbeat, "beat", lambda: beats.append(1))
    monkeypatch.setattr(C.time, "sleep", lambda s: None)
    t = iter([0, 0, 3, 6, 9, 12, 100])
    monkeypatch.setattr(C.time, "time", lambda: next(t))
    C._sleep_beating(10)
    assert len(beats) >= 2
