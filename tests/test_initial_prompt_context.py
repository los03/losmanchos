"""_initial_prompt: bağlam paketi (skill+graf+obs+strateji) TASK prompt'una girmeli.
Regresyon: tanımsız `user_message` NameError'ı yutuluyordu, paket hiç eklenmiyordu."""
import pytest


class _FakeClient:
    session_id = "fake"

    def create_session(self):
        return "fake"

    def get_last_message_id(self):
        return 0

    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        yield "x"


@pytest.fixture
def loop(tmp_path, monkeypatch):
    import config
    for k in ("state_dir", "work_dir", "base_dir"):
        d = tmp_path / k
        d.mkdir()
        monkeypatch.setattr(config.CONFIG, k, d)
    monkeypatch.setattr(config.CONFIG, "prompt_refine", False)
    from agent.loop import AgentLoop
    return AgentLoop(_FakeClient())


def test_baglam_paketi_prompta_girer(loop, monkeypatch):
    import agent.context_pack as cp
    seen = {}

    def fake(msg, budget_chars=0):
        seen["msg"] = msg
        return "## BAGLAM-PAKETI-ISARETI"

    monkeypatch.setattr(cp, "for_task", fake)
    from agent.loop_prompts import TaskState
    st = TaskState(request="example.com tara")
    st.plan = ["adim 1"]
    out = loop._initial_prompt(st)
    assert "BAGLAM-PAKETI-ISARETI" in out
    assert seen["msg"] == "example.com tara"      # state.request ile çağrılır
