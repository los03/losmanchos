"""AgentLoop.run() akis testi: sahte LLM + sahte executor (ag/state yok).
run() adimlara bolunurken davranisin ayni kaldigini kilitler."""
from types import SimpleNamespace as NS

import pytest

import agent.loop as L
from agent import executor


class FakeStore:
    def __init__(self):
        self.calls = []
        self.data = {}

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        def f(*a, **k):
            self.calls.append((name, a))
            return None
        return f


class FakeCtx(FakeStore):
    def set_command(self, *a):
        self.calls.append(("set_command", a))


def make_loop(monkeypatch, intent, replies, plan=("adim1",), exec_ok=True):
    lp = L.AgentLoop.__new__(L.AgentLoop)
    infos = []
    lp.client = object()
    for n in ("memory", "session", "templates", "timeline", "replay", "stats", "bus", "trace"):
        setattr(lp, n, FakeStore())
    lp.context = FakeCtx()
    lp.on_token = lambda t: None
    lp.on_info = infos.append
    lp.on_command = lambda c: None
    lp.on_output = lambda o, ok: None
    lp.stop_requested = False
    lp._current_project = None
    lp.infos = infos
    lp.asked = []
    it = iter(replies)

    def ask(prompt, task_type="chat"):
        lp.asked.append((task_type, prompt))
        return next(it, "")
    lp._ask = ask
    lp._system_prompt = lambda *a, **k: ""
    lp._identity_prefix = lambda: ""
    lp._get_history = lambda: ""
    lp._initial_prompt = lambda state, project=None: "ILK"
    lp._continue_prompt = lambda state, msg: "DEVAM:" + msg
    lp._iterative_improve = lambda **k: ""
    lp._run_with_method = lambda *a, **k: ""          # genel motor yetersiz -> eski akis
    monkeypatch.setattr("agent.intent.classify_intent", lambda m, client=None: intent)
    monkeypatch.setattr(L, "analyze", lambda *a, **k: None)
    monkeypatch.setattr(L, "format_analysis", lambda a: "")
    monkeypatch.setattr(L, "run_checks", lambda a: [])
    monkeypatch.setattr(L.planner, "generate_plan", lambda c, m: list(plan))
    monkeypatch.setattr(L.planner, "is_chat_message", lambda m, client=None: False)
    ran = []

    def fake_run(cmd, timeout=None):
        ran.append(cmd)
        return NS(output="out", ok=exec_ok, backups=[], skipped=None, exit_code=0 if exec_ok else 1,
                  new_files=[], truncated=lambda n: "out")
    monkeypatch.setattr(executor, "run", fake_run)
    monkeypatch.setattr(L.reflector, "reflect_on_failure", lambda *a, **k: "")
    lp.ran = ran
    return lp


def test_command_then_done(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\necho hi\n```", "DONE", "OZET"])
    out = lp.run("bir sey yap")
    assert out == "OZET"
    assert lp.ran == ["echo hi"]
    assert ("add_episode", ("bir sey yap", "success")) in lp.memory.calls
    assert any(c[0] == "clear" for c in lp.session.calls)
    assert lp.asked[1][1].startswith("DEVAM:Son komut basarili ve plan tamamlandi")


def test_empty_replies_stop(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["", ""])
    out = lp.run("x")
    assert out.startswith("⚠ ")
    assert ("add_episode", ("x", "incomplete")) in lp.memory.calls
    assert lp.asked[1][1] == "Önceki yanıt boştu. Komut veya DONE yaz."


def test_same_command_three_times_stops(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\nls\n```"] * 5, plan=("a", "b"))
    out = lp.run("x")
    assert out.startswith("⚠ ")
    assert lp.ran == ["ls", "ls"]          # 3. tekrarda calistirilmadan durur


def test_failed_command_gets_hint(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\nfoo\n```", ""], exec_ok=False)
    lp.run("x")
    assert any("Komut HATA verdi" in p for _, p in lp.asked)


def test_chat_intent_returns_text(monkeypatch):
    lp = make_loop(monkeypatch, "CHAT", ["merhaba dunya"])
    out = lp.run("selam")
    assert "merhaba dunya" in out
    assert lp._chat_printed is True


def test_method_engine_result_is_returned(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", [])
    lp._run_with_method = lambda *a, **k: "MOTOR SONUCU"
    assert lp.run("x") == "MOTOR SONUCU"
    assert lp.ran == []
