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
