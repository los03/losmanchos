import pytest

from agent import claude_bridge as B


def _client(monkeypatch, age=5, rows=None, push=True, timeout=0.05):
    monkeypatch.setattr(B, "presence_age", lambda: age)
    sent = []
    monkeypatch.setattr(B, "_append_inbox", lambda row: sent.append(row) or push)
    monkeypatch.setattr(B, "_remote_outbox", lambda: rows() if callable(rows) else (rows or []))
    monkeypatch.setattr(B.time, "sleep", lambda s: None)
    c = B.ClaudeBridgeClient()
    c.timeout, c.poll = timeout, 0
    return c, sent


def _run(c, prompt="soru"):
    return "".join(c.complete(prompt, "sistem"))


def test_absent_raises_fast_without_sending(monkeypatch):
    c, sent = _client(monkeypatch, age=None)
    with pytest.raises(B.ClaudeBridgeError, match="bağlı değil"):
        _run(c)
    assert sent == []
    c, sent = _client(monkeypatch, age=9999)
    with pytest.raises(B.ClaudeBridgeError):
        _run(c)
    assert sent == []


def test_answer_returned(monkeypatch):
    holder = {}
    c, sent = _client(monkeypatch, rows=lambda: [{"id": holder["id"], "text": "cevap!"}], timeout=5)
    orig = B._append_inbox
    monkeypatch.setattr(B, "_append_inbox", lambda row: holder.update(id=row["id"]) or True)
    assert _run(c) == "cevap!"


def test_timeout_raises(monkeypatch):
    c, sent = _client(monkeypatch, rows=[{"id": "baska", "text": "x"}])
    with pytest.raises(B.ClaudeBridgeError, match="zamanında"):
        _run(c)
    assert len(sent) == 1 and sent[0]["prompt"] == "soru"


def test_push_failure_raises(monkeypatch):
    c, _ = _client(monkeypatch, push=False)
    with pytest.raises(B.ClaudeBridgeError, match="gönderilemedi"):
        _run(c)


def test_empty_answer_raises(monkeypatch):
    holder = {}
    c, _ = _client(monkeypatch, rows=lambda: [{"id": holder["id"], "text": "  "}], timeout=5)
    monkeypatch.setattr(B, "_append_inbox", lambda row: holder.update(id=row["id"]) or True)
    with pytest.raises(B.ClaudeBridgeError, match="boş"):
        _run(c)


def test_secret_redacted_and_truncated(monkeypatch):
    c, sent = _client(monkeypatch, rows=[])
    big = "a" * 50000 + " ghp_" + "Z" * 30
    with pytest.raises(B.ClaudeBridgeError):
        _run(c, big)
    assert "ghp_" not in sent[0]["prompt"] and len(sent[0]["prompt"]) <= B.MAX_PROMPT + 5


def test_failover_falls_to_next_when_claude_absent(monkeypatch):
    from agent.failover import FailoverClient

    class Boom:
        def complete(self, *a, **k):
            raise RuntimeError("kota")

    class Evren:
        def complete(self, *a, **k):
            yield "evren-cevap"
    c, _ = _client(monkeypatch, age=None)
    f = FailoverClient(Boom(), [("claude-kopru", lambda: c), ("evren", Evren)])
    assert "".join(f.complete("x")) == "evren-cevap" and f.last_used == "evren"
