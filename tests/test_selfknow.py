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


def test_oz_bilgi_ortak_calisma_beyin_internet():
    """Öz-bilgi: Claude ile GitHub'da ortak çalışma, beyin/nöron yapısı, internet, boşta evrim."""
    from agent.selfknow import self_knowledge
    t = self_knowledge()
    assert "Claude" in t and "board" in t                   # Claude ile pano üzerinden eşgüdüm
    assert "noron" in t and "sinaps" in t                   # beyin yapısı (öz-harita)
    assert "INTERNET" in t and "allowlist" in t             # internet ortama bağlı
    assert "BOSTA" in t                                     # boşta kendiliğinden evrim
    assert "bilinc degil" in t                              # abartı yok: görselleştirme, bilinç değil
    assert "SU AN BURADA" in t and "yer=" in t              # canlı ortam/yetenek sondası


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


def test_compact_kisa_ama_kritik_gercekleri_korur():
    from agent import selfknow as sk
    tam, kisa = sk.self_knowledge(), sk.self_knowledge(compact=True)
    assert len(kisa) < len(tam) * 0.5                       # token tasarrufu: yarisindan az
    assert "OZ-BILGI" in kisa and "LLM" in kisa
    assert "claude/continue" not in kisa or "dal" in kisa   # dal bilgisi live
    assert "EVOLUTION" in kisa and "pull --ff-only" in kisa
    assert "allowlist" in kisa and "bilinc degil" in kisa    # internet siniri + abartisiz beyin
    assert "guard.py" in kisa                                # hakem siniri


def test_head_onbellekli_alt_surec_tekrarlanmaz(monkeypatch):
    from agent import selfknow as sk
    sk._head_cache.clear()
    n = {"c": 0}

    def fake(*a, **k):
        n["c"] += 1
        return "x"
    monkeypatch.setattr(sk, "_git", fake)
    sk._head(); sk._head(); sk._head()
    assert n["c"] == 2                                      # dal + commit, bir kez
    sk._head_cache.clear()


def test_sohbet_oneki_kisa_blogu_kullanir(monkeypatch):
    from agent import selfknow as sk
    from agent.loop import AgentLoop
    stub = type("L", (), {})()
    cagri = []
    orj = sk.self_knowledge
    monkeypatch.setattr(sk, "self_knowledge", lambda compact=False: cagri.append(compact) or orj(compact))
    AgentLoop._identity_prefix(stub)
    assert cagri == [True]
