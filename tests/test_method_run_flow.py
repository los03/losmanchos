"""MethodRunner.run akış kilidi (bölme refaktöründen önce yazıldı): _execute/_next_action stub'lı.

Odak: deneme sınırı, ağ-engeli devre kesici, atla/dur kararları, bulgu kaydı,
alternatif + selfheal tetikleme koşulları ve rapor notları.
"""
import pytest

from agent.method import MethodRunner, Observation


class _C:
    def complete(self, *a, **k):
        yield ""


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import selfheal
    monkeypatch.setattr(selfheal, "solve", lambda task, n=5: (False, "stub"))


def mk(n_steps=3, domain="yazilim", obs=None, decisions=None, monkeypatch=None):
    """obs: sırayla _execute sonuçları; decisions: sırayla _next_action sonuçları (dict)."""
    log = {"info": [], "err": [], "ok": [], "exec": [], "next": [], "alt": 0}
    r = MethodRunner(
        client=_C(), expertise={"domain": domain, "steps": [{"action": f"adim{i}"} for i in range(n_steps)]},
        task="gorev", learn_key="gorev",
        on_info=log["info"].append, on_error=log["err"].append, on_success=log["ok"].append)
    o, d = list(obs or []), list(decisions or [])
    r._initial_plan = lambda: {"kind": "shell", "action": "echo ilk"}

    def _next(last, idx):
        log["next"].append(idx)
        return d.pop(0) if d else {"decision": "devam", "kind": "shell", "action": f"echo s{idx}"}
    r._next_action = _next

    def _exe(spec):
        log["exec"].append(spec.get("action"))
        return o.pop(0) if o else Observation(kind="success", detail="tamam")
    r._execute = _exe
    r._try_all_options = lambda spec, unres: log.__setitem__("alt", log["alt"] + 1)
    r._learn_strategy = lambda: None
    r._maybe_save_skill = lambda: None
    return r, log


def S(**k):
    return Observation(kind="success", detail="ok", **k)


def NR(reason):
    return Observation(kind="no_response", reason=reason, detail=f"yok-{reason}")


def test_hepsi_basarili_alternatif_yok():
    r, log = mk(3)
    r.run()
    assert [x.resolved for x in r.results] == [True, True, True]
    assert log["alt"] == 0 and r._env_blocked is False
    assert log["exec"] == ["echo ilk", "echo s1", "echo s2"]


def test_son_adimda_karar_sorulmaz():
    r, log = mk(2)
    r.run()
    assert log["next"] == [1]          # yalnız adım 0 sonrası; son adım sonrası sorulmaz


def test_kayitli_next_spec_tekrar_sorulmaz():
    r, log = mk(3)
    r.run()
    # adım1 ve adım2 için next_spec önceki kararda hazırdı: _next_action 2 kez (idx 1,2) çağrılır
    assert log["next"] == [1, 2]


def test_dur_karari_kalanlari_atlar():
    r, log = mk(3, decisions=[{"decision": "dur", "kind": "none"}])
    r.run()
    assert len(r.results) == 1
    assert "  🛑 LLM 'dur' dedi" in log["info"]


def test_atla_karari_sonraki_adima_gecer():
    r, log = mk(3, decisions=[{"decision": "atla", "kind": "shell", "action": "echo X"}])
    r.run()
    assert "  ⏭ LLM 'atla' dedi" in log["info"]
    assert len(r.results) == 3


def test_deneme_siniri_adimi_atlar():
    r, log = mk(2)
    r._attempts["0:echo ilk"] = 3          # 4. deneme -> sınır (3) aşılır
    r.run()
    assert r.results[0].observation.kind == "skipped"
    assert r.results[0].observation.detail == "max deneme"
    assert r.results[0].decision == "atla" and r.results[0].resolved is False
    assert "  ⚠ 3 deneme asildi, adim atlaniyor" in log["info"]
    assert log["exec"] == ["echo s1"] or len(log["exec"]) == 1


def test_gosterim_turleri():
    r, log = mk(4, obs=[S(), NR("unknown"), Observation(kind="error_response", detail="HTTP 500"),
                        Observation(kind="skipped", detail="atlandi")])
    r.run()
    assert "  ✓ ok" in log["ok"]
    assert any(e.startswith("  ⚠ yanit yok (unknown): yok-unknown") for e in log["err"])
    assert "  ✗ HTTP 500" in log["err"]
    assert "  · atlandi" in log["info"]


def test_yanit_yok_hafizaya_not():
    r, _ = mk(1, obs=[NR("ssl")])
    r.run()
    assert any("adim 1 | yanit yok (ssl): yok-ssl" in n for n in r.memory_notes)


@pytest.mark.parametrize("reason", ["reset", "dns", "timeout"])
def test_ag_engeli_iki_ustuste_durdurur(reason):
    r, log = mk(5, obs=[NR(reason), NR(reason)])
    rep = r.run()
    assert r._env_blocked is True and len(r.results) == 2
    assert log["alt"] == 0                       # alternatifler ATLANIR
    assert "## ORTAM ENGELİ" in rep
    assert any("ORTAM ENGELİ: hedefe bu ağdan erişilemiyor" in e for e in log["err"])


def test_ag_engeli_sayaci_gercek_yanitla_sifirlanir():
    r, _ = mk(5, obs=[NR("dns"), S(), NR("dns"), S(), S()])
    r.run()
    assert r._env_blocked is False and len(r.results) == 5


def test_ag_engeli_diger_sebepte_saymaz():
    r, _ = mk(3, obs=[NR("unknown"), NR("unknown"), NR("unknown")])
    r.run()
    assert r._env_blocked is False and len(r.results) == 3


def test_bulgu_kaydedilir():
    f = {"var": True, "severity": "high", "type": "SQLi", "evidence": "x" * 300}
    r, log = mk(2, decisions=[{"decision": "devam", "kind": "shell", "action": "echo y", "finding": f}])
    r.run()
    assert r.results[0].observation.finding == f
    assert any(i.startswith("  🎯 BULGU [high]: SQLi — " + "x" * 80) for i in log["info"])
    assert any(n == "BULGU[high] SQLi: " + "x" * 200 for n in r.memory_notes)


def test_cozulmemis_adim_alternatifleri_dener(monkeypatch):
    r, log = mk(2, obs=[Observation(kind="error_response", detail="e"), S()])
    import agent.ask_user as AU
    monkeypatch.setattr(AU, "propose_options", lambda **k: {"options": []})
    r.run()
    assert log["alt"] == 1
    assert any("1 adim cozulemedi" in i for i in log["info"])


def test_alternatif_uretilemezse_hata_loglanir(monkeypatch):
    import agent.ask_user as AU

    def boom(**k):
        raise RuntimeError("llm yok")
    monkeypatch.setattr(AU, "propose_options", boom)
    r, log = mk(1, obs=[Observation(kind="error_response", detail="e")])
    r.run()
    assert "Alternatif uretilemedi: llm yok" in log["err"]


def _selfheal_spy(monkeypatch, ret):
    import selfheal
    calls = []
    monkeypatch.setattr(selfheal, "solve", lambda task, n=5: calls.append((task, n)) or ret)
    return calls


def test_selfheal_cogunluk_cozulmediyse_calisir_basari_notu(monkeypatch):
    import agent.ask_user as AU
    monkeypatch.setattr(AU, "propose_options", lambda **k: {})
    calls = _selfheal_spy(monkeypatch, (True, "cozuldu"))
    r, log = mk(2, obs=[Observation(kind="error_response", detail="e")] * 2)
    rep = r.run()
    assert calls == [("gorev", 5)]
    assert "\n\n## SELFHEAL\n✓ cozuldu" in rep
    assert any(n.startswith("COZUM: gorev | selfheal -> cozuldu") for n in r.memory_notes)
    assert "  ✓ selfheal: cozuldu" in log["ok"]


def test_selfheal_basarisiz_notu(monkeypatch):
    import agent.ask_user as AU
    monkeypatch.setattr(AU, "propose_options", lambda **k: {})
    _selfheal_spy(monkeypatch, (False, "olmadi"))
    r, log = mk(1, obs=[Observation(kind="error_response", detail="e")])
    rep = r.run()
    assert "\n\n## SELFHEAL\n✗ olmadi" in rep
    assert "  ✗ selfheal başarısız: olmadi" in log["err"]


def test_selfheal_yarisi_cozulduyse_calismaz(monkeypatch):
    import agent.ask_user as AU
    monkeypatch.setattr(AU, "propose_options", lambda **k: {})
    calls = _selfheal_spy(monkeypatch, (True, "x"))
    r, _ = mk(2, obs=[S(), Observation(kind="error_response", detail="e")])
    r.run()
    assert calls == []                 # 1*2 < 2 değil


def test_selfheal_exception_yakalanir(monkeypatch):
    import agent.ask_user as AU
    monkeypatch.setattr(AU, "propose_options", lambda **k: {})
    import selfheal

    def boom(task, n=5):
        raise SystemExit(3)
    monkeypatch.setattr(selfheal, "solve", boom)
    r, log = mk(1, obs=[Observation(kind="error_response", detail="e")])
    r.run()
    assert "selfheal hata: 3" in log["err"]


def test_bos_adimlar():
    r, log = mk(0)
    assert r.run() == "⚠ Metodoloji bos."
    assert log["err"] == ["Expertise'ten adim gelmedi, calistirilamiyor."]


def test_stop_requested_hic_adim_calistirmaz():
    r, log = mk(3)
    r.stop_requested = True
    r.run()
    assert r.results == [] and log["exec"] == []


def test_ogrenme_hatalari_yutulur():
    r, _ = mk(1)
    r._learn_strategy = lambda: (_ for _ in ()).throw(RuntimeError("x"))
    r._maybe_save_skill = lambda: (_ for _ in ()).throw(RuntimeError("y"))
    assert "TAMAMLANDI" in r.run()
