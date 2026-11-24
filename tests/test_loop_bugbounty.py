"""loop_bugbounty birim testleri: hedef yetki kapısı + istenen test tespiti.

GÜVENLİK: hedef AÇIKÇA verilmediyse tarama YAPILMAMALI (sessizce varsayılana
düşmek izinsiz tarama riski). Hedef varken recon+motor yoluna geçer."""
import pytest
from agent.loop import AgentLoop


class FakeClient:
    def __init__(self): self.session_id = "fake"
    def create_session(self): return "fake"
    def get_last_message_id(self): return 0
    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        yield ""


@pytest.fixture
def loop(tmp_path, monkeypatch):
    import config
    for n in ("state", "work", "base"):
        (tmp_path / n).mkdir()
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    monkeypatch.setattr(config.CONFIG, "prompt_refine", False)
    lp = AgentLoop(FakeClient())
    lp.compactor.threshold = 9999
    return lp


def test_hedef_yoksa_tarama_yapmaz(loop):
    # GÜVENLİK KAPISI: adres yoksa sor, varsayılana DÜŞME
    out = loop._run_bugbounty_shortcut("bana bir pentest yap")
    assert "Hedef belirtilmedi" in out
    assert "YETKİLİ" in out or "yetkili" in out.lower()


def test_hedefli_motor_yoluna_gecer(loop, monkeypatch):
    # recon'u (ağ) ve motoru mock'la — want tespitini + yönlendirmeyi doğrula
    import agent.bugbounty as BB
    monkeypatch.setattr(BB, "detect_tools", lambda: {}, raising=False)
    monkeypatch.setattr(BB, "parallel_recon",
                        lambda domain, tools, log=None: {"subdomains": [], "wayback": [], "ports": []},
                        raising=False)
    monkeypatch.setattr(BB, "analyze_with_llm",
                        lambda recon, client, log=None: {"summary": "-", "interesting": []},
                        raising=False)
    captured = {}
    def _fake_method(user_message, target=None, extra_context="", recon=None):
        captured["target"] = target; captured["extra"] = extra_context
        return "✅ motor sonucu"
    monkeypatch.setattr(loop, "_run_with_method", _fake_method)

    out = loop._run_bugbounty_shortcut("testphp.vulnweb.com sqli ve xss testi yap")
    assert out == "✅ motor sonucu"
    assert "testphp.vulnweb.com" in captured["target"]
    # 'sql' ve 'xss' anahtarları istenen testlere yansıdı
    assert "sqli" in captured["extra"] and "xss" in captured["extra"]
