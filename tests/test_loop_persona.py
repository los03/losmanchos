"""AgentLoop persona bağlama: karakter hem sistem isteminde hem sohbet kimlik önekinde geçer."""
import pytest


class FakeClient:
    def __init__(self): self.session_id = "fake"
    def create_session(self): return "fake"
    def get_last_message_id(self): return 0
    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        yield "ok"


@pytest.fixture
def loop(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    (tmp_path / "state").mkdir(); (tmp_path / "work").mkdir(); (tmp_path / "base").mkdir()
    from agent.loop import AgentLoop
    return AgentLoop(FakeClient())


def test_persona_sistem_isteminde(loop):
    from agent import persona
    sp = loop._system_prompt("full")
    assert persona.DEFAULT["ad"] in sp


def test_persona_sohbet_onekinde(loop):
    from agent import persona
    pre = loop._identity_prefix()
    assert persona.DEFAULT["ad"] in pre
    assert "Losmanchos" in pre   # sistem adı da korunur


def test_persona_override_prompta_yansir(loop, monkeypatch):
    import config
    from agent import persona
    persona.save({"ad": "Zeynep", "soyad": "Kod"}, base=config.CONFIG.base_dir)
    assert "Zeynep" in loop._identity_prefix()
    assert "Zeynep" in loop._system_prompt("full")


def test_ilgili_skill_otomatik_yuklenir(loop, monkeypatch):
    import config
    from pathlib import Path
    monkeypatch.setattr(config.CONFIG, "base_dir", Path(__file__).resolve().parent.parent)
    loop._original_message = "bu web sayfasından veri çek ve markdown yap"
    sp = loop._system_prompt("full")
    assert "AKTİF SKILL" in sp


def test_lean_istemde_skill_govdesi_yok(loop, monkeypatch):
    import config
    from pathlib import Path
    monkeypatch.setattr(config.CONFIG, "base_dir", Path(__file__).resolve().parent.parent)
    loop._original_message = "bu web sayfasından veri çek ve markdown yap"
    assert "AKTİF SKILL" not in loop._system_prompt("chat")


def test_ilgili_mcp_onerilir(loop):
    loop._original_message = "github deposunda issue aç"
    sp = loop._system_prompt("full")
    assert "İLGİLİ MCP" in sp and "github" in sp
