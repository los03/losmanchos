"""AgentLoop.run entegrasyon: dispatch yolları uçtan uca (sahte client, ağ yok).
run() bölündükten sonra kontrol akışının korunduğunu doğrular."""
import pytest


class FakeClient:
    """DeepSeek yerine: complete() sabit yanıt verir, oturum yok."""
    def __init__(self, reply="Merhaba, ben Los."):
        self.reply = reply
        self.session_id = "fake"
    def create_session(self): return "fake"
    def get_last_message_id(self): return 0
    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        yield self.reply


@pytest.fixture
def loop(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    (tmp_path / "state").mkdir(); (tmp_path / "work").mkdir(); (tmp_path / "base").mkdir()
    monkeypatch.setattr(config.CONFIG, "prompt_refine", False)   # ekstra LLM çağrısı olmasın
    from agent.loop import AgentLoop
    lp = AgentLoop(FakeClient())
    lp.compactor.threshold = 9999   # test sırasında compaction tetiklenmesin
    return lp


def test_run_command_dogrudan_calisir(loop):
    # "echo" düz komut -> RUN_COMMAND -> executor, LLM'e gitmez
    out = loop.run("echo entegrasyon_testi | cat")   # | sinyali -> RUN_COMMAND
    assert "entegrasyon_testi" in out


def test_chat_yanit_dondurur(loop, monkeypatch):
    # kısa selam -> CHAT -> fake client yanıtı
    import agent.planner as planner
    monkeypatch.setattr(planner, "is_chat_message", lambda *a, **k: True)
    out = loop.run("selam nasılsın bugün")
    assert out and isinstance(out, str)


def test_dispatch_intent_none_disinda_doner(loop):
    # RUN_COMMAND için _dispatch_intent string döndürür (None değil)
    r = loop._dispatch_intent("ls -la")
    assert r is not None and isinstance(r, str)


def test_prepare_turn_mesaji_dondurur(loop):
    # _prepare_turn erken-dönüşsüz, mesajı döndürür
    assert loop._prepare_turn("merhaba dünya") == "merhaba dünya"


def test_task_method_motoruyla_doner_legacy_calismaz(loop, monkeypatch):
    """TASK: method motoru iyi sonuç verince _run_task onu döndürür, legacy çalışmaz."""
    loop._last_intent = "TASK"
    monkeypatch.setattr(loop, "_run_with_method", lambda *a, **k: "✅ method motoru sonucu")
    called = {"legacy": False}
    def _legacy(*a, **k):
        called["legacy"] = True; return "legacy"
    monkeypatch.setattr(loop, "_legacy_task_loop", _legacy)
    out = loop._run_task("bir görev yap", report=None)
    assert out == "✅ method motoru sonucu" and called["legacy"] is False


def test_task_method_yetersizse_legacy_e_duser(loop, monkeypatch):
    """Method motoru '⚠' ile dönerse legacy fallback çalışır."""
    loop._last_intent = "TASK"
    monkeypatch.setattr(loop, "_run_with_method", lambda *a, **k: "⚠ yetersiz")
    monkeypatch.setattr(loop, "_legacy_task_loop", lambda *a, **k: "legacy sonuç")
    out = loop._run_task("bir görev", report=None)
    assert out == "legacy sonuç"


def test_ogrenilen_katman_llmsiz_calisir(loop, monkeypatch):
    """Görev geçmiş stratejiyle güçlü eşleşince LLM'e gitmeden komutları çalıştırır."""
    import agent.learned_router as LR
    monkeypatch.setattr(LR, "find_learned_solution",
                        lambda t, min_score=0.7: {"commands": ["echo ogrenilen_cevap"],
                                                   "past_task": "benzer gorev", "score": 0.9, "uses": 2})
    called = {"method": False}
    monkeypatch.setattr(loop, "_run_with_method", lambda *a, **k: called.__setitem__("method", True) or "LLM")
    loop._last_intent = "TASK"
    out = loop._run_task("bilinen bir görev", report=None)
    assert "ogrenilen_cevap" in out and "LLM kullanılmadı" in out
    assert called["method"] is False       # method motoru (LLM) HİÇ çağrılmadı


def test_ogrenilmemis_gorev_llm_yoluna_gider(loop, monkeypatch):
    import agent.learned_router as LR
    monkeypatch.setattr(LR, "find_learned_solution", lambda t, min_score=0.7: None)
    monkeypatch.setattr(loop, "_run_with_method", lambda *a, **k: "✅ LLM sonucu")
    loop._last_intent = "TASK"
    out = loop._run_task("yepyeni bir görev", report=None)
    assert out == "✅ LLM sonucu"           # öğrenilmemiş -> LLM


def test_llm_yoluna_dusunce_metrik_sayar(loop, monkeypatch, tmp_path):
    """Öğrenilen katman çözemezse record(llm_free=False) çağrılır (oran anlamlı olsun)."""
    import agent.learned_router as LR
    monkeypatch.setattr(LR, "find_learned_solution", lambda t, min_score=0.7: None)
    rec = {"calls": []}
    monkeypatch.setattr(LR, "record", lambda llm_free: rec["calls"].append(llm_free))
    monkeypatch.setattr(loop, "_run_with_method", lambda *a, **k: "✅ LLM")
    loop._last_intent = "TASK"
    loop._run_task("yeni görev", report=None)
    assert False in rec["calls"]   # LLM kullanımı sayıldı
