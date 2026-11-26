"""Canlı öz-bilgi bloğu: LLM kimliği, model, güncelleme yolu, sınırlar."""
from config import CONFIG


def test_blok_llm_model_ve_guncelleme_icerir(monkeypatch):
    monkeypatch.setattr(CONFIG, "provider", "openai", raising=False)
    monkeypatch.setattr(CONFIG, "openai_model", "auto", raising=False)
    from agent.selfknow import self_knowledge, model_label
    assert model_label() == "openai-uyumlu/auto"
    t = self_knowledge()
    assert "LLM" in t and "openai-uyumlu/auto" in t
    assert "pull --ff-only" in t and "EVOLUTION" in t
    assert "claude/continue" in t


def test_sinir_hakem_dosyalarini_listeler():
    from agent.selfknow import self_knowledge
    assert "guard.py" in self_knowledge()


def test_model_label_saglayicilar(monkeypatch):
    from agent.selfknow import model_label
    monkeypatch.setattr(CONFIG, "provider", "deepseek", raising=False)
    assert model_label().startswith("deepseek/")
    monkeypatch.setattr(CONFIG, "provider", "local", raising=False)
    assert model_label() == "yerel-model"


def test_git_yoksa_cokmez(monkeypatch):
    import agent.selfknow as sk
    monkeypatch.setattr(sk.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    assert "OZ-BILGI" in sk.self_knowledge()


def test_loop_promptlari_blogu_tasir():
    from agent.loop import AgentLoop
    stub = type("L", (), {})()
    stub._self_knowledge_safe = lambda: AgentLoop._self_knowledge_safe(stub)
    assert "OZ-BILGI" in AgentLoop._identity_prefix(stub)
