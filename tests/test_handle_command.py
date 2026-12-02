"""handle_command davranış kilidi (bölme refaktöründen önce yazıldı).

Her /komut: True döner (işlendi), bilinmeyen komut False döner.
"""
import pytest

import losmanchos


class _Split:
    def __init__(self):
        self.msgs = []

    def _rec(self, kind):
        return lambda m="", *a, **k: self.msgs.append((kind, str(m)))

    def __getattr__(self, k):
        if k in ("status", "success", "error", "warn", "info"):
            return self._rec(k)
        raise AttributeError(k)


class _Client:
    session_id = "abcdef123456"

    class session_file:  # noqa: N801
        @staticmethod
        def exists():
            return False

    def create_session(self):
        self.session_id = "newsession00"

    def complete(self, *a, **k):
        return iter(["x"])


class _Loop:
    def evolve_generations(self, n):
        return f"evrim:{n}"

    def revert_to_good(self):
        return "geri-alindi"

    def _get_history(self):
        return []


@pytest.fixture
def env():
    return _Client(), _Loop(), {"tokens": 7, "steps": 2}, _Split()


def _run(cmd, env):
    client, loop, st, split = env
    return losmanchos.handle_command(cmd, client, loop, st, split), split, st


def test_bilinmeyen_komut_false(env):
    ok, _, _ = _run("/yokboyle", env)
    assert ok is False


def test_new_oturumu_sifirlar(env):
    env[2]["tokens"] = 99
    ok, split, st = _run("/new", env)
    assert ok is True
    assert st == {"tokens": 0, "steps": 0}
    assert any("Yeni oturum: newsessi" in m for _, m in split.msgs)


def test_tokens(env):
    ok, split, _ = _run("/tokens", env)
    assert ok is True
    assert ("status", "Toplam token: ~7") in split.msgs


def test_model_degistirir(env):
    from config import CONFIG
    old = CONFIG.model
    try:
        ok, split, _ = _run("/model reasoner", env)
        assert ok is True and CONFIG.model == "deepseek-reasoner"
        ok, split, _ = _run("/model bozuk", env)
        assert ok is True and CONFIG.model == "deepseek-reasoner"
    finally:
        CONFIG.model = old


def test_version(env):
    ok, split, _ = _run("/version", env)
    assert ok is True
    assert any(m.startswith("Losmanchos v") for _, m in split.msgs)


def test_evrimles_sayi_ve_varsayilan(env, capsys):
    _run("/evrimles 5", env)
    assert "evrim:5" in capsys.readouterr().out
    _run("/evolve", env)
    assert "evrim:3" in capsys.readouterr().out
    _run("/evrimles abc", env)
    assert "evrim:3" in capsys.readouterr().out


def test_geridon(env, capsys):
    ok, _, _ = _run("/geridon", env)
    assert ok is True
    assert "geri-alindi" in capsys.readouterr().out


def test_edin_argumansiz_kullanim_hatasi(env):
    ok, split, _ = _run("/edin", env)
    assert ok is True
    assert any(k == "error" and "Kullanım" in m for k, m in split.msgs)


def test_edin_hata_yakalanir(env, monkeypatch):
    import agent.feature_transplant as ft

    def boom(*a, **k):
        raise RuntimeError("patladi")
    monkeypatch.setattr(ft, "transplant_from_repo", boom)
    ok, split, _ = _run("/edin /tmp/olmayan-yol", env)
    assert ok is True
    assert any(k == "error" and "Edin hatası" in m for k, m in split.msgs)


def test_hatirla_bos_arguman_kaydetmez(env):
    ok, split, _ = _run("/hatirla", env)
    assert ok is True
    assert split.msgs == []


def test_status_alias_durum_degil_status_bar(env, monkeypatch):
    """/status ilk dal (status_bar) tarafından işlenir; /durum build_status'a gider."""
    calls = []
    monkeypatch.setattr(losmanchos.render, "status_bar",
                        lambda *a, **k: calls.append("bar"))
    ok, _, _ = _run("/status", env)
    assert ok is True and calls == ["bar"]


@pytest.mark.parametrize("cmd", ["/help", "/komutlar", "/commands", "/hakkinda",
                                 "/nedir", "/about", "/soyagaci", "/lineage",
                                 "/evrimgecmis"])
def test_bilgi_komutlari_true(env, cmd, monkeypatch):
    monkeypatch.setattr(losmanchos.render, "menu", lambda *a, **k: None)
    ok, _, _ = _run(cmd, env)
    assert ok is True


def test_exit_sys_exit0(env):
    with pytest.raises(SystemExit) as ei:
        _run("/exit", env)
    assert ei.value.code == 0


# ---- refaktör öncesi ek davranış kilitleri (dağıtım tablosu) ----

@pytest.mark.parametrize("cmd", ["/quit", "/q"])
def test_exit_aliaslari(env, cmd):
    with pytest.raises(SystemExit) as ei:
        _run(cmd, env)
    assert ei.value.code == 0


def test_reset_alias_new(env):
    ok, split, st = _run("/reset", env)
    assert ok is True and st == {"tokens": 0, "steps": 0}
    assert split.msgs == [("success", "Yeni oturum: newsessi")]


def test_hatirla_arguman_kaydeder(env, monkeypatch):
    saved = []

    class _M:
        def add_fact(self, a):
            saved.append(a)

    monkeypatch.setattr(losmanchos.mem_mod, "Memory", _M)
    ok, split, _ = _run("/hatirla kedi mavi", env)
    assert ok is True and saved == ["kedi mavi"]
    assert split.msgs == [("success", "Kaydedildi: kedi mavi")]


def test_memory_bos(env, monkeypatch, capsys):
    class _M:
        def summary(self):
            return ""

    monkeypatch.setattr(losmanchos.mem_mod, "Memory", _M)
    ok, split, _ = _run("/memory", env)
    assert ok is True and split.msgs == [("status", "Bellek:")]
    assert "(boş)" in capsys.readouterr().out


def test_undo(env, monkeypatch):
    from tools import backup
    monkeypatch.setattr(backup, "restore_latest", lambda: "geri yuklendi")
    ok, split, _ = _run("/undo", env)
    assert ok is True and split.msgs == [("status", "geri yuklendi")]


def test_model_arguman_yok_durum_yazar(env):
    from config import CONFIG
    ok, split, _ = _run("/model", env)
    assert ok is True and split.msgs == [("status", f"Model: {CONFIG.model} (chat|reasoner)")]


@pytest.mark.parametrize("cmd", ["/geridon", "/revert"])
def test_geridon_aliaslari(env, cmd, capsys):
    ok, _, _ = _run(cmd, env)
    assert ok is True and "geri-alindi" in capsys.readouterr().out


@pytest.mark.parametrize("cmd", ["/evrimles 5", "/evolve 5"])
def test_evrim_aliaslari(env, cmd, capsys):
    ok, _, _ = _run(cmd, env)
    assert ok is True and "evrim:5" in capsys.readouterr().out


def test_doktor_net_bayragi(env, monkeypatch, capsys):
    import agent.doctor as d
    seen = {}
    monkeypatch.setattr(d, "run_checks", lambda net=False: seen.setdefault("net", net) or [])
    monkeypatch.setattr(d, "format_report", lambda r: "RAPOR")
    ok, _, _ = _run("/doctor --net", env)
    assert ok is True and seen["net"] is True and "RAPOR" in capsys.readouterr().out
    seen.clear()
    _run("/doktor", env)
    assert seen["net"] is False


def test_araclar_ve_aliaslari(env, monkeypatch, capsys):
    import agent.toolsets as ts
    monkeypatch.setattr(ts, "status_text", lambda: "TS-DURUM")
    for c in ("/araclar", "/toolset", "/toolsets"):
        ok, _, _ = _run(c, env)
        assert ok is True
    assert capsys.readouterr().out.count("TS-DURUM") == 3


def test_compact_hata_yakalanir(env):
    ok, split, _ = _run("/compact", env)      # _Loop'ta compactor yok -> hata yakalanmalı
    assert ok is True and split.msgs and split.msgs[0][0] == "error"
    assert split.msgs[0][1].startswith("Özetleme hatası:")


def test_upgrade_cmd_upgrade_cagirir(env, monkeypatch):
    seen = []
    monkeypatch.setattr(losmanchos, "_cmd_upgrade", lambda loop, split: seen.append("u"))
    ok, _, _ = _run("/upgrade", env)
    assert ok is True and seen == ["u"]


@pytest.mark.parametrize("cmd", ["/edin x", "/transplant x"])
def test_edin_aliaslari(env, cmd, monkeypatch):
    seen = []
    monkeypatch.setattr(losmanchos, "_cmd_edin", lambda arg, client, split: seen.append(arg))
    ok, _, _ = _run(cmd, env)
    assert ok is True and seen == ["x"]


def test_komut_adi_buyuk_kucuk_duyarli(env):
    ok, _, _ = _run("/TOKENS", env)
    assert ok is False


def test_mcp_komutu(env, monkeypatch, capsys):
    from tools import mcp_tools
    monkeypatch.setattr(mcp_tools, "mcp_listele", lambda: "LISTE")
    monkeypatch.setattr(mcp_tools, "mcp_oner", lambda t: "ONER:" + t)
    monkeypatch.setattr(mcp_tools, "mcp_cagir", lambda a, g="{}": "CAGIR:%s:%s" % (a, g))
    for c in ("/mcp", "/mcp oner github issue", "/mcp cagir s.echo {\"a\": 1}"):
        ok, _, _ = _run(c, env)
        assert ok is True
    out = capsys.readouterr().out
    assert "LISTE" in out and "ONER:github issue" in out and 'CAGIR:s.echo:{"a": 1}' in out
