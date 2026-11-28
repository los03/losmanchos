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


# ── LLM hız limiti: sohbet yolunda bekle+yeniden dene, traceback yok, oturum sıfırlanmaz ──
class _QuotaClient(FakeClient):
    def __init__(self, fail_times, reply="tamam"):
        super().__init__(reply)
        self.fail_times, self.calls, self.created = fail_times, 0, 0
    def create_session(self):
        self.created += 1
        return "yeni"
    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        from agent.client import QuotaExceeded
        self.calls += 1
        if self.calls <= self.fail_times:
            raise QuotaExceeded("Mesajlar çok sık. Daha sonra tekrar deneyin.")
        yield self.reply


def _quota_loop(loop, monkeypatch, fail_times):
    import agent.loop as L

    class _NoSpin:                      # spinner thread'i testte susturulur, durdurma sayılır
        stops = 0
        def __init__(self, *a, **k): pass
        def start(self): pass
        def stop(self): type(self).stops += 1
    _NoSpin.stops = 0
    monkeypatch.setattr(L, "activity", _NoSpin)
    loop._test_spin = _NoSpin
    sleeps = []
    monkeypatch.setattr(loop, "_rate_sleep", lambda s: sleeps.append(s))
    loop.client = _QuotaClient(fail_times)
    infos = []
    loop.on_info = infos.append
    return sleeps, infos


def test_hiz_limiti_bekleyip_basarir(loop, monkeypatch, capsys):
    sleeps, infos = _quota_loop(loop, monkeypatch, fail_times=1)
    out = loop._ask("selam", task_type="chat")
    assert out == "tamam" and sleeps == [8]
    assert any("hız limiti" in i for i in infos)
    assert loop.client.created == 0                       # oturum sıfırlanmadı
    assert "Traceback" not in capsys.readouterr().err


def test_hiz_limiti_ikinci_beklemede_basarir(loop, monkeypatch):
    sleeps, _ = _quota_loop(loop, monkeypatch, fail_times=2)
    assert loop._ask("selam", task_type="chat") == "tamam" and sleeps == [8, 16]


def test_hiz_limiti_surerse_bos_doner_ve_yonlendirir(loop, monkeypatch, capsys):
    sleeps, infos = _quota_loop(loop, monkeypatch, fail_times=99)
    assert loop._ask("selam", task_type="chat") == "" and sleeps == [8, 16]
    assert any("bekleyip tekrar dene" in i for i in infos)
    assert "Traceback" not in capsys.readouterr().err
    assert loop.client.created == 0


def test_hiz_limiti_disi_hata_degismedi(loop, monkeypatch):
    class Boom(FakeClient):
        def complete(self, *a, **k):
            raise RuntimeError("baska bir hata")
            yield
    loop.client = Boom()
    assert loop._ask("selam", task_type="chat") == ""


def test_hata_yolunda_spinner_durur(loop, monkeypatch):
    # sızan spinner heartbeat'e nabız atıp hang bekçisini kör ederdi
    class Boom(FakeClient):
        def complete(self, *a, **k):
            raise RuntimeError("baska bir hata")
            yield
    _quota_loop(loop, monkeypatch, fail_times=0)
    loop.client = Boom()
    assert loop._ask("selam", task_type="chat") == ""
    assert loop._test_spin.stops >= 1


def test_hiz_limiti_yolunda_spinner_durur(loop, monkeypatch):
    _quota_loop(loop, monkeypatch, fail_times=1)
    assert loop._ask("selam", task_type="chat") == "tamam"
    assert loop._test_spin.stops >= 1


# ─── _dispatch_intent dalları (özel niyetler) ───

def _set_intent(monkeypatch, value):
    import agent.intent as I
    monkeypatch.setattr(I, "classify_intent", lambda text, client=None: value)


def test_dispatch_ui_command(loop, monkeypatch):
    _set_intent(monkeypatch, "UI_COMMAND")
    monkeypatch.setattr(loop, "_handle_ui_command", lambda m: "UI_OK")
    assert loop._dispatch_intent("/clear") == "UI_OK"


def test_dispatch_bug_bounty(loop, monkeypatch):
    _set_intent(monkeypatch, "BUG_BOUNTY")
    monkeypatch.setattr(loop, "_run_bugbounty_shortcut", lambda m: "BB_OK")
    assert loop._dispatch_intent("testphp.vulnweb.com pentest") == "BB_OK"


def test_dispatch_evolution(loop, monkeypatch):
    _set_intent(monkeypatch, "EVOLUTION")
    monkeypatch.setattr(loop, "_run_evolution", lambda m: "EVO_OK")
    assert loop._dispatch_intent("kendini gelistir") == "EVO_OK"


def test_dispatch_self_check(loop, monkeypatch):
    _set_intent(monkeypatch, "TASK")
    out = loop._dispatch_intent("self-check yap")
    assert "halind" in out.lower() or "kontrol" in out.lower()   # preflight çıktısı


def test_dispatch_task_none_duser(loop, monkeypatch):
    # TASK + özel tetikleyici yok -> None (normal TASK akışına düşer)
    _set_intent(monkeypatch, "TASK")
    assert loop._dispatch_intent("sıradan bir görev tanımı") is None


def test_run_task_bugbounty_keyword_kisayolu(loop, monkeypatch):
    # intent TASK olsa bile 'pentest' gibi anahtar kelime kısa devreye sokar
    monkeypatch.setattr(loop, "_try_learned_layer", lambda m: None)
    monkeypatch.setattr(loop, "_run_bugbounty_shortcut", lambda m: "BB_SHORTCUT")
    loop._last_intent = "TASK"
    assert loop._run_task("siteye pentest yap", report=None) == "BB_SHORTCUT"


def test_run_task_chat_dali(loop, monkeypatch):
    monkeypatch.setattr(loop, "_try_learned_layer", lambda m: None)
    import agent.planner as planner
    monkeypatch.setattr(planner, "is_chat_message", lambda *a, **k: True)
    loop._last_intent = "CHAT"
    out = loop._run_task("nasılsın bugün", report=None)
    assert out and isinstance(out, str)


# ─── Hızlı yol (_try_oneshot): basit iş -> 1 LLM çağrısı ───

def test_oneshot_basari(loop):
    loop.client = FakeClient("```bash\necho tek_atis_calisti\n```")
    out = loop._try_oneshot("work klasorune not oluştur")
    assert out is not None and "Tek-atış" in out and "tek_atis_calisti" in out


def test_oneshot_soru_atlar(loop):
    # soru -> hiç LLM çağırmadan None (basit iş değil)
    called = {"n": 0}
    class Spy(FakeClient):
        def complete(self, *a, **k):
            called["n"] += 1
            yield self.reply
    loop.client = Spy("```bash\necho x\n```")
    assert loop._try_oneshot("bu nasıl yapılır?") is None
    assert called["n"] == 0


def test_oneshot_fiil_yoksa_atlar(loop):
    assert loop._try_oneshot("merhaba dünya güzel gün") is None


def test_oneshot_yapilamaz_none(loop):
    loop.client = FakeClient("YAPILAMAZ")
    assert loop._try_oneshot("imkansız bir şey oluştur") is None


def test_oneshot_basarisiz_komut_fallback(loop):
    loop.client = FakeClient("```bash\nfalse\n```")   # exit!=0
    assert loop._try_oneshot("bir şey çalıştır") is None   # -> motora düşer


def test_oneshot_run_task_motora_gitmez(loop, monkeypatch):
    # _try_oneshot başarınca _run_with_method HİÇ çağrılmaz
    monkeypatch.setattr(loop, "_try_learned_layer", lambda m: None)
    loop.client = FakeClient("```bash\necho hizli_yol\n```")
    called = {"method": False}
    monkeypatch.setattr(loop, "_run_with_method",
                        lambda *a, **k: called.__setitem__("method", True) or "MOTOR")
    loop._last_intent = "TASK"
    out = loop._run_task("work'e dosya oluştur", report=None)
    assert "Tek-atış" in out and called["method"] is False


# ─── _try_oneshot dayanıklılık (LLM çıktı varyasyonları) ───

def test_oneshot_fencesiz_komut(loop):
    loop.client = FakeClient("echo fenceless_ok")
    out = loop._try_oneshot("work'e bir şey yaz")
    assert out and "fenceless_ok" in out


def test_oneshot_dollar_onek_temizlenir(loop):
    loop.client = FakeClient("```bash\n$ echo dollar_ok\n```")
    out = loop._try_oneshot("bir komut çalıştır")
    # "$ echo" değil "echo" çalıştı (çıktı dollar_ok) -> önek temizlendi
    assert out and "dollar_ok" in out
    assert out.rstrip().endswith("dollar_ok")   # komutun ÇIKTISI var = gerçekten çalıştı


def test_oneshot_prose_plus_fence(loop):
    loop.client = FakeClient("İşte komut:\n```bash\necho mixed_ok\n```\nUmarım işe yarar.")
    out = loop._try_oneshot("dosya oluştur")
    assert out and "mixed_ok" in out


def test_oneshot_compound_tek_satir(loop, tmp_path):
    loop.client = FakeClient("```bash\nmkdir -p altdizin && echo compound_ok\n```")
    out = loop._try_oneshot("klasör oluştur ve yaz")
    assert out and "compound_ok" in out


def test_oneshot_sadece_prose_bail(loop):
    loop.client = FakeClient("Bu görevi yapmak için önce şu adımları dikkatle izlemeniz gerekir efendim.")
    assert loop._try_oneshot("bir şey oluştur") is None   # komut değil -> motora


def test_oneshot_sonra_learned_replay_llmsiz(loop, monkeypatch):
    """VİZYON HALKASI: hızlı yol (1 çağrı) komutu öğrenir -> aynı iş 2. kez gelince
    öğrenme katmanı LLM'e HİÇ gitmeden (0 çağrı) oynatır."""
    import importlib, agent.strategy_memory as SM, agent.learned_router as LR
    importlib.reload(SM); SM._STRATEGY = None
    importlib.reload(LR)
    task = "work klasorune kayit.txt olustur icine ok yaz"
    loop.client = FakeClient("```bash\necho kayit_ok\n```")
    out1 = loop._try_oneshot(task)                 # 1. kez: 1 LLM çağrısı
    assert out1 and "kayit_ok" in out1
    # 2. kez: learned layer devreye girer, LLM yok
    out2 = loop._try_learned_layer(task)
    assert out2 is not None and "LLM kullanılmadı" in out2 and "kayit_ok" in out2


def test_oneshot_orijinal_mesaj_kullanir(loop, monkeypatch):
    """Hızlı yol, prompt-engineer'ın çok-satırlı refine'ını DEĞİL ham orijinali
    kullanmalı (yoksa '\n' guard'ı takılıp motora düşer)."""
    monkeypatch.setattr(loop, "_try_learned_layer", lambda m: None)
    loop._original_message = "work klasorune dosya olustur"   # temiz, tek satır
    loop.client = FakeClient("```bash\necho orig_ok\n```")
    called = {"method": False}
    monkeypatch.setattr(loop, "_run_with_method",
                        lambda *a, **k: called.__setitem__("method", True) or "MOTOR")
    loop._last_intent = "TASK"
    # _run_task'a GELEN mesaj çok satırlı (refine edilmiş) olsa bile hızlı yol orijinalle çalışır
    out = loop._run_task("İşte komut:\n```bash\necho x\n```\nAçıklama satırı.", report=None)
    assert "orig_ok" in out and called["method"] is False


def test_oneshot_exit0_ama_hata_ciktisi_basari_sayilmaz(loop, monkeypatch):
    # `find yok | wc -l` pipe nedeniyle exit 0 verir ama stderr hata basar -> motora düş, strateji KAYDEDİLMEZ
    import agent.strategy_memory as SM
    kayit = []
    monkeypatch.setattr(SM, "get_strategy", lambda: type("S", (), {"record": lambda self, *a, **k: kayit.append(a)})())
    loop.client = FakeClient("```bash\nfind yok_dizin_xyz -name '*.py' | wc -l\n```")
    assert loop._try_oneshot("py dosyalarını listele") is None
    assert kayit == []


def test_ogrenilen_katman_hata_ciktisini_basari_saymaz(loop, monkeypatch):
    import agent.learned_router as LR
    monkeypatch.setattr(LR, "find_learned_solution", lambda m, min_score=0.7: {
        "commands": ["find yok_dizin_xyz -name '*.py' | wc -l"], "past_task": "gecmis", "score": 1.0, "uses": 1})
    sonuc = []
    monkeypatch.setattr(LR, "record_outcome", lambda past, ok: sonuc.append(ok))
    assert loop._try_learned_layer("py say") is None      # LLM yoluna düşer
    assert sonuc == [False]                                # fails++ -> 2'de güvenilmez olur
