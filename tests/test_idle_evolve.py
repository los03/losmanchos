"""agent/idle_evolve.py: boşta gated öz-geliştirme — karar, tick yolları, toggle.
GÜVENLİK: tick her zaman autopilot.run_once üstünden gider (revert/test kapısı orada)."""
from agent import idle_evolve as IE


def test_should_run_bosta_ve_kota():
    assert IE._should_run(1300, [], 1_000_000, 1200, 1) is True
    assert IE._should_run(1000, [], 1_000_000, 1200, 1) is False       # yeterince boşta değil
    assert IE._should_run(1300, [1_000_000 - 10], 1_000_000, 1200, 1) is False  # saatlik kota dolu
    assert IE._should_run(1300, [0], 1_000_000, 1200, 1) is True        # 1 saatten eski damga sayılmaz


def test_tick_pano_isi_varsa_oneri_cagrilmaz(monkeypatch):
    from agent import autopilot
    seen = {"ro": 0}

    def ro(runner=None):
        seen["ro"] += 1
        return {"action": "done", "id": "x"}
    monkeypatch.setattr(autopilot, "run_once", ro)

    def boom():
        raise AssertionError("pano işi varken öneri üretilmemeli")
    r = IE.tick(propose_fn=boom)
    assert r["action"] == "done" and seen["ro"] == 1


def test_tick_bos_ise_oneri_ekle_ve_tekrar_kos(monkeypatch):
    from agent import autopilot
    seen = {"ro": 0, "added": None}

    def ro(runner=None):
        seen["ro"] += 1
        return {"action": "bos"} if seen["ro"] == 1 else {"action": "done", "id": "y"}
    monkeypatch.setattr(autopilot, "run_once", ro)
    monkeypatch.setattr(autopilot, "add_task", lambda t, who=None, sync=True: seen.__setitem__("added", t) or "id1")
    r = IE.tick(propose_fn=lambda: "testsiz modüle test ekle")
    assert r["action"] == "done" and seen["ro"] == 2
    assert seen["added"].startswith("[oto-evrim]")        # fikir panoya [oto-evrim] olarak eklendi


def test_tick_oneri_yoksa_bos(monkeypatch):
    from agent import autopilot
    monkeypatch.setattr(autopilot, "run_once", lambda runner=None: {"action": "bos"})
    r = IE.tick(propose_fn=lambda: None)
    assert r["action"] == "bos" and "iyileştirme" in r["msg"]


def test_start_kapali(monkeypatch):
    monkeypatch.setenv("LOS_IDLE_EVOLVE", "0")
    msgs = []
    assert IE.start(lambda: False, write=msgs.append) is None
    assert any("KAPALI" in m for m in msgs)


def test_propose_llm_hatasinda_none(monkeypatch):
    class Boom:
        def complete(self, *a, **k):
            raise RuntimeError("token yok")
    assert IE.propose(client=Boom()) is None


def test_evrim_gunlugu_ve_nesil(monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    from agent import autopilot
    monkeypatch.setattr(autopilot, "run_once", lambda runner=None: {"action": "done", "id": "g1"})
    IE.tick()
    assert IE.generation() == 1                            # done -> nesil 1
    monkeypatch.setattr(autopilot, "run_once", lambda runner=None: {"action": "bos"})
    IE.tick(propose_fn=lambda: None)                       # öneri yok -> nesil değişmez
    assert IE.generation() == 1
    led = IE.ledger()
    assert len(led) == 2 and led[0]["action"] == "done" and led[-1]["action"] == "bos"
    assert led[0]["gen"] == 1


def test_tick_llm_hatasi_bos_degil_hata(monkeypatch):
    """Kota/ağ hatası 'önerilecek iyileştirme yok' diye kaydedilmez."""
    from agent import autopilot

    class Boom:
        def complete(self, *a, **k):
            raise RuntimeError("Kullanım sınırına ulaşıldı")
    monkeypatch.setattr(autopilot, "run_once", lambda runner=None: {"action": "bos"})
    monkeypatch.setattr(IE, "_PROMPT", "{ctx}")
    monkeypatch.setattr(IE, "_context", lambda: "")
    import agent.client as cl
    monkeypatch.setattr(cl, "make_client", lambda *a, **k: Boom())
    monkeypatch.setattr(IE, "record", lambda r, idea=None: None)
    r = IE.tick()
    assert r["action"] == "hata" and "Kullanım" in r["msg"]


def test_tick_bos_yanit_hata_sayilir(monkeypatch):
    from agent import autopilot

    class Empty:
        def complete(self, *a, **k):
            return iter(())
    monkeypatch.setattr(autopilot, "run_once", lambda runner=None: {"action": "bos"})
    monkeypatch.setattr(IE, "_PROMPT", "{ctx}")
    monkeypatch.setattr(IE, "_context", lambda: "")
    import agent.client as cl
    monkeypatch.setattr(cl, "make_client", lambda *a, **k: Empty())
    monkeypatch.setattr(IE, "record", lambda r, idea=None: None)
    assert IE.tick()["action"] == "hata"


def test_gercek_yok_yaniti_bos_kalir(monkeypatch):
    from agent import autopilot

    class No:
        def complete(self, *a, **k):
            yield "yok"
    monkeypatch.setattr(autopilot, "run_once", lambda runner=None: {"action": "bos"})
    monkeypatch.setattr(IE, "_PROMPT", "{ctx}")
    monkeypatch.setattr(IE, "_context", lambda: "")
    import agent.client as cl
    monkeypatch.setattr(cl, "make_client", lambda *a, **k: No())
    monkeypatch.setattr(IE, "record", lambda r, idea=None: None)
    r = IE.tick()
    assert r["action"] == "bos" and "iyileştirme" in r["msg"]


def test_tick_llm_hatasi_ana_sebebi_ledgera_yazar(tmp_path, monkeypatch):
    """Evrim turu: pano bos + LLM zinciri tukendi -> action=hata, mesajda ANA saglayici hatasi (yalniz 'Claude bagli degil' degil)."""
    from agent import idle_evolve as E
    from agent.failover import FailoverClient

    class Bad:
        def __init__(self, m):
            self.m = m

        def complete(self, *a, **k):
            raise RuntimeError(self.m)
            yield  # noqa: B901 — jeneratör

    c = FailoverClient(Bad("deepseek 401 token"), [("claude", lambda: Bad("Claude bagli degil"))])
    monkeypatch.setattr(E, "_ledger_path", lambda: tmp_path / "evrim.jsonl")
    monkeypatch.setattr("agent.autopilot.run_once", lambda runner=None: {"action": "bos"})
    r = E.tick(propose_fn=lambda: E.propose(client=c))
    assert r["action"] == "hata" and "deepseek 401" in r["msg"]
    assert "deepseek 401" in E.ledger()[-1]["msg"]


def test_context_kanit_icerir_ve_teshis_hatasi_dusurmez(monkeypatch):
    from agent import idle_evolve as IE
    monkeypatch.setattr(IE, "ledger", lambda limit=60: [{"action": "revert", "idea": "agent/x.py test ekle", "msg": "test kırıldı"}])
    c = IE._context()
    assert "SON DENEMELER" in c and "agent/x.py test ekle" in c
    import agent.evolve_diag as D
    monkeypatch.setattr(D, "diagnose", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    assert isinstance(IE._context(), str)                    # teşhis patlasa da bağlam döner
