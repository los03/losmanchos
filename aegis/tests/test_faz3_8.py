import json, threading
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from aegis.api import create_app
from aegis.llm import FakeProvider
from aegis.runtime import wire
from aegis.scheduler import Scheduler
from aegis import worker, policy
from aegis.selfimprove import SelfImprovement

KEYS = {"o": ("operator", "olga"), "a": ("approver", "ali"), "adm": ("admin", "root"), "v": ("viewer", "vera")}
H = lambda k: {"X-API-Key": k}
@pytest.fixture
def app(tmp_path):
    a = create_app(keys=KEYS, root=tmp_path); wire(a.state.orch, FakeProvider(), a.state.audit); return a
def sub(app, kind, agent, cap, payload=None, **kw):
    t = app.state.orch.submit(kind, agent, cap, "olga", payload or {}, **kw); return t
def st(app, t): return app.state.db.one("SELECT * FROM tasks WHERE id=?", (t,))

def test_dependencies_order_and_blocking(app):
    o = app.state.orch
    a = sub(app, "remember", "memory", "memory.write", {"content": "birinci"})
    b = sub(app, "recall", "memory", "memory.read", {"query": "birinci"}, depends_on=[a])
    assert o.run_once() == a and o.run_once() == b
    bad = sub(app, "nohandler", "qa", "test.run", max_attempts=1); o.run_once()
    dep = sub(app, "recall", "memory", "memory.read", {"query": "x"}, depends_on=[bad]); o.run_once()
    assert st(app, bad)["status"] == "failed" and st(app, dep)["status"] == "blocked"

def test_memory_search(app):
    o = app.state.orch
    sub(app, "remember", "memory", "memory.write", {"content": "nginx yapılandırma hatası düzeltildi"}); sub(app, "remember", "memory", "memory.write", {"content": "alakasız not"})
    o.run_once(); o.run_once()
    r = TestClient(app).get("/memory", params={"q": "nginx hatası"}, headers=H("v")).json()
    assert len(r) == 1 and "nginx" in r[0]["content"]

def test_soc_bruteforce_ioc_and_web(app):
    o = app.state.orch
    lines = [f"sshd: Failed password for root from 10.0.0.9 port {i}" for i in range(6)] + ["GET /?id=1 union select 1 from 7.7.7.7", "conn from 6.6.6.6 ok"]
    sub(app, "ioc_load", "threat_intel", "feeds.read", {"iocs": ["6.6.6.6"]}); o.run_once()
    t = sub(app, "analyze_logs", "soc", "logs.read", {"lines": lines}); o.run_once()
    assert json.loads(st(app, t)["result"])["findings"] == 3
    sev = {f["severity"] for f in TestClient(app).get("/findings", headers=H("v")).json()}; assert sev == {"high", "medium", "critical"}

def test_report_and_health(app):
    o = app.state.orch
    h = sub(app, "health_check", "ceo", "report"); o.run_once()
    assert json.loads(st(app, h)["result"])["audit_chain_ok"] is True

def make_proj(tmp_path):
    (tmp_path / "tests").mkdir(); (tmp_path / "app.py").write_text("def f(): return 1\n")
    (tmp_path / "tests/test_app.py").write_text("from app import f\ndef test_f(): assert f()==1\n")
    (tmp_path / "aegis").mkdir(); (tmp_path / "aegis/policy.py").write_text("# korumalı\n")
def test_self_improvement_flow(tmp_path):
    make_proj(tmp_path); a = create_app(keys=KEYS, root=tmp_path); si = a.state.si
    with pytest.raises(policy.PolicyError): si.propose("kötü", {"aegis/policy.py": "x"}, "olga")
    with pytest.raises(policy.PolicyError): si.propose("kaçış", {"../x.py": "x"}, "olga")
    bad = si.propose("bozar", {"app.py": "def f(): return 2\n"}, "olga"); assert not si.evaluate(bad)["ok"]
    with pytest.raises(policy.PolicyError): si.apply(bad)
    good = si.propose("iyi", {"app.py": "def f():\n    return 1\n"}, "olga"); assert si.evaluate(good)["ok"]
    with pytest.raises(policy.PolicyError): si.apply(good)  # onaysız uygulanamaz
    aid = a.state.db.one("SELECT id FROM approvals WHERE task_id=?", (-good,))["id"]; a.state.orch.ap.decide(aid, True, "ali")
    si.apply(good); assert "    return 1" in (tmp_path / "app.py").read_text()
    si.rollback(good); assert (tmp_path / "app.py").read_text() == "def f(): return 1\n"

def test_scheduler_no_pileup(app):
    now = [1000.0]; s = Scheduler(app.state.orch, jobs=[("h", 10, "health_check", "ceo", "report")], now=lambda: now[0])
    assert len(s.tick()) == 1; now[0] += 11; assert s.tick() == []  # önceki hâlâ bekliyor

def test_worker_runs_and_respects_killswitch(app):
    o = app.state.orch; t = sub(app, "health_check", "ceo", "report")
    worker.run(o, max_iterations=3, sleep=lambda s: None); assert st(app, t)["status"] == "done"
    app.state.orch.kill.set(True, "root"); t2 = sub(app, "health_check", "ceo", "report")
    worker.run(o, max_iterations=3, sleep=lambda s: None); assert st(app, t2)["status"] == "queued"

def test_dashboard_metrics_usage(app):
    c = TestClient(app); assert "AEGIS" in c.get("/dashboard").text
    assert c.get("/metrics").status_code == 401
    m = c.get("/metrics", headers=H("v")).text; assert "aegis_audit_chain_ok 1" in m
    assert "llm_calls" in c.get("/usage", headers=H("v")).json()
