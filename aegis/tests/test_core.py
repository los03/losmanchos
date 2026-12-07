import pytest
from fastapi.testclient import TestClient
from aegis.api import create_app
from aegis import policy
from aegis.db import DB
from aegis.audit import AuditLog

KEYS = {"v": ("viewer", "vera"), "o": ("operator", "olga"), "a": ("approver", "ali"), "adm": ("admin", "root")}
def H(k): return {"X-API-Key": k}
@pytest.fixture
def c(): return TestClient(create_app(keys=KEYS))

def test_auth_and_rbac(c):
    assert c.get("/agents").status_code == 401
    assert c.get("/agents", headers=H("v")).status_code == 200 and len(c.get("/agents", headers=H("v")).json()) == 12
    body = {"kind": "x", "agent_id": "qa", "capability": "test.run"}
    assert c.post("/tasks", json=body, headers=H("v")).status_code == 403
    assert c.post("/tasks", json=body, headers=H("o")).status_code == 200

def test_least_privilege_and_forbidden(c):
    r = c.post("/tasks", json={"kind": "x", "agent_id": "qa", "capability": "deploy"}, headers=H("o")); assert r.status_code == 403
    r = c.post("/tasks", json={"kind": "x", "agent_id": "self_improvement", "capability": "policy_change"}, headers=H("o")); assert r.status_code == 403

def test_scope_enforced(c):
    orch = c.app.state.orch; orch.handlers["scan"] = lambda t: {"ok": 1}
    tid = c.post("/tasks", json={"kind": "scan", "agent_id": "vulnerability", "capability": "scan.authorized", "payload": {"target": "evil.com"}}, headers=H("o")).json()["id"]
    orch.run_once()
    assert [t for t in c.get("/tasks", headers=H("v")).json() if t["id"] == tid][0]["status"] == "denied"
    c.post("/scopes", json={"target": "*.lab.test"}, headers=H("adm"))
    tid = c.post("/tasks", json={"kind": "scan", "agent_id": "vulnerability", "capability": "scan.authorized", "payload": {"target": "https://a.lab.test/x"}}, headers=H("o")).json()["id"]
    orch.run_once()
    assert [t for t in c.get("/tasks", headers=H("v")).json() if t["id"] == tid][0]["status"] == "done"

def test_critical_needs_human_approval(c):
    orch = c.app.state.orch; orch.handlers["dep"] = lambda t: {"deployed": True}
    tid = c.post("/tasks", json={"kind": "dep", "agent_id": "devsecops", "capability": "deploy"}, headers=H("o")).json()["id"]
    assert orch.run_once() is None  # onaysız çalışmaz
    aid = c.get("/approvals", headers=H("v")).json()[0]["id"]
    assert c.post(f"/approvals/{aid}", json={"approve": True}, headers=H("o")).status_code == 403
    c.post(f"/approvals/{aid}", json={"approve": True}, headers=H("a"))
    assert orch.run_once() == tid

def test_killswitch_blocks(c):
    orch = c.app.state.orch; orch.handlers["t"] = lambda t: {}
    c.post("/tasks", json={"kind": "t", "agent_id": "qa", "capability": "test.run"}, headers=H("o"))
    assert c.post("/killswitch/on", headers=H("o")).status_code == 403
    c.post("/killswitch/on", headers=H("adm")); assert orch.run_once() is None
    c.post("/killswitch/off", headers=H("adm")); assert orch.run_once() is not None

def test_retry_is_bounded(c):
    orch = c.app.state.orch
    def boom(t): raise RuntimeError("x")
    orch.handlers["b"] = boom
    tid = c.post("/tasks", json={"kind": "b", "agent_id": "qa", "capability": "test.run"}, headers=H("o")).json()["id"]
    for _ in range(10):
        c.app.state.db.exec("UPDATE tasks SET not_before=0 WHERE id=?", (tid,)); orch.run_once()
    t = c.app.state.db.one("SELECT * FROM tasks WHERE id=?", (tid,))
    assert t["status"] == "failed" and t["attempts"] == 3

def test_audit_chain_detects_tampering(c):
    c.post("/tasks", json={"kind": "t", "agent_id": "qa", "capability": "test.run"}, headers=H("o"))
    assert c.get("/audit", headers=H("v")).json()["chain_ok"]
    c.app.state.db.exec("UPDATE audit_log SET actor='mallory' WHERE seq=1")
    r = c.get("/audit", headers=H("v")).json(); assert not r["chain_ok"] and r["broken_at"] == 1

def test_protected_paths():
    assert not policy.may_modify("aegis/policy.py") and not policy.may_modify("./aegis/audit.py")
    assert policy.may_modify("aegis/agents/registry.py")
