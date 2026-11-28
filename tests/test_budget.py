import json

from agent import budget

NOW = 1_800_000_000


def _w(p, rows):
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def test_off_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("LOS_DAILY_TOKENS", raising=False)
    assert budget.status(tmp_path / "m.jsonl", NOW)["mode"] == "off"


def test_modes(tmp_path, monkeypatch):
    monkeypatch.setenv("LOS_DAILY_TOKENS", "1000")
    p = tmp_path / "m.jsonl"
    _w(p, [{"ts": NOW - 10, "est_tokens": 500}])
    assert budget.status(p, NOW)["mode"] == "ok"
    _w(p, [{"ts": NOW - 10, "est_tokens": 850}])
    assert budget.status(p, NOW)["mode"] == "lean"
    _w(p, [{"ts": NOW - 10, "est_tokens": 600, "real_tokens": 1200}])
    assert budget.status(p, NOW)["mode"] == "stop"


def test_old_days_ignored(tmp_path, monkeypatch):
    monkeypatch.setenv("LOS_DAILY_TOKENS", "1000")
    p = tmp_path / "m.jsonl"
    _w(p, [{"ts": budget.day_start(NOW) - 5, "est_tokens": 5000}])
    assert budget.used_today(p, NOW) == 0


def test_bad_lines_and_missing_file(tmp_path, monkeypatch):
    monkeypatch.setenv("LOS_DAILY_TOKENS", "1000")
    p = tmp_path / "m.jsonl"
    p.write_text("garbage\n[1]\n" + json.dumps({"ts": NOW, "est_tokens": 7}) + "\n")
    assert budget.used_today(p, NOW) == 7
    assert budget.used_today(tmp_path / "yok.jsonl", NOW) == 0


def test_loop_run_refuses_when_exhausted(monkeypatch):
    import types
    from agent.loop import AgentLoop
    monkeypatch.setattr(budget, "exhausted", lambda: True)
    monkeypatch.setattr(budget, "status", lambda *a, **k: {"used": 10, "limit": 5})
    out = AgentLoop.run(types.SimpleNamespace(), "merhaba")
    assert out.startswith("⛔") and "10/5" in out
