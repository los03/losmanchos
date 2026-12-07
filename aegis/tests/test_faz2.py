import json, pytest
from aegis.api import create_app
from aegis.llm import FakeProvider, OpenAIProvider, LLMError
from aegis.runtime import wire
from aegis.agents.base import Agent, BudgetExceeded
from aegis.agents.impl import QAAgent, DeveloperAgent
from aegis import policy

KEYS = {"o": ("operator", "olga")}
def setup(llm):
    app = create_app(keys=KEYS); o = app.state.orch
    wire(o, llm, app.state.audit, cwd="."); return app, o
def status(app, tid): return app.state.db.one("SELECT * FROM tasks WHERE id=?", (tid,))

def test_ceo_plans_and_respects_policy():
    plan = json.dumps([{"kind": "test", "agent_id": "qa", "capability": "test.run"},
                       {"kind": "x", "agent_id": "qa", "capability": "deploy"},        # yetkisiz -> reddedilmeli
                       {"kind": "x", "agent_id": "ceo", "capability": "policy_change"}])  # yasak -> reddedilmeli
    app, o = setup(FakeProvider({"Hedefi": plan}))
    tid = o.submit("plan", "ceo", "orchestrate", "olga", {"goal": "kaliteyi kontrol et"})
    o.run_once()
    r = json.loads(status(app, tid)["result"]); assert len(r["submitted"]) == 1 and r["planned"] == 3
    whys = [e for e in app.state.audit.entries() if e["action"] == "plan.step_rejected"]; assert len(whys) == 2

def test_ceo_bad_llm_output_is_safe():
    app, o = setup(FakeProvider({"Hedefi": "bu json değil"}))
    tid = o.submit("plan", "ceo", "orchestrate", "olga", {"goal": "g"}); o.run_once()
    assert json.loads(status(app, tid)["result"])["submitted"] == []

def test_qa_only_allowlisted_command(tmp_path):
    app, o = setup(FakeProvider())
    tid = o.submit("test", "qa", "test.run", "olga", {"cmd": "rm -rf /"}); o.run_once()
    t = status(app, tid); assert t["status"] == "denied" and "izin listesinde" in t["error"]

def test_developer_never_applies_and_protected_paths():
    app, o = setup(FakeProvider())
    ok = o.submit("propose", "developer", "code.propose", "olga", {"path": "aegis/agents/impl.py", "goal": "g"}); o.run_once()
    r = json.loads(status(app, ok)["result"]); assert r["applied"] is False and r["proposal"]
    bad = o.submit("propose", "developer", "code.propose", "olga", {"path": "aegis/policy.py", "goal": "g"}); o.run_once()
    assert status(app, bad)["status"] == "denied"

def test_llm_budget_limit():
    class A(Agent):
        id = "qa"; max_llm_calls = 2
    app = create_app(keys=KEYS); a = A(FakeProvider(), app.state.audit)
    a.ask("1"); a.ask("2")
    with pytest.raises(BudgetExceeded): a.ask("3")

def test_openai_requires_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(LLMError): OpenAIProvider()
