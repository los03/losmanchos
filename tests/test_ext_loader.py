"""Edinilen özellik (yatay gen) keşif + çağrı; ext_loader kendini saymaz."""
import importlib, pytest


@pytest.fixture
def el(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "agent").mkdir()
    import agent.ext_loader as E
    importlib.reload(E)
    return E, tmp_path


def test_bos_basta(el):
    E, _ = el
    assert E.count() == 0 and E.list_ext() == {}


def test_ext_listelenir_ama_loader_haric(el):
    E, root = el
    (root / "agent" / "ext_loader.py").write_text("def x(): pass\n")   # kendi -> sayılmaz
    (root / "agent" / "ext_kripto.py").write_text("def sifrele(s):\n    return s[::-1]\n\ndef _gizli():\n    pass\n")
    d = E.list_ext()
    assert "ext_kripto" in d and "ext_loader" not in d
    assert d["ext_kripto"] == ["sifrele"]   # _gizli (private) listelenmez


def test_call_ext(el, monkeypatch):
    E, root = el
    (root / "agent" / "ext_kripto.py").write_text("def sifrele(s):\n    return s[::-1]\n")
    import sys
    monkeypatch.syspath_prepend(str(root))
    r = E.call_ext("kripto", "sifrele", s="abc")   # ext_ öneki opsiyonel
    assert r == "cba"
    assert "yok" in E.call_ext("kripto", "olmayan").lower()
    assert "yok" in E.call_ext("hicyok", "x").lower()


def test_use_ext_araci(tmp_path, monkeypatch):
    """use_ext aracı edinilen özelliği JSON args ile çağırır."""
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "agent").mkdir()
    (tmp_path / "agent" / "ext_kripto.py").write_text("def sifrele(s):\n    return s.upper()\n")
    import agent.ext_loader as E; importlib.reload(E)
    import tools.ext_tools as T; importlib.reload(T)
    out = T.use_ext("kripto", "sifrele", args='{"s": "abc"}')
    assert out == "ABC"
    assert "json" in T.use_ext("kripto", "sifrele", args="bozuk").lower()


def test_health_check_bozuk_devre_disi(tmp_path, monkeypatch):
    """Bozuk ext_ modülü import'ta patlarsa .disabled'a alınır, sağlam kalır."""
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "agent").mkdir()
    import agent.ext_loader as E; importlib.reload(E)
    (tmp_path / "agent" / "ext_iyi.py").write_text("def f():\n    return 1\n")
    (tmp_path / "agent" / "ext_bozuk.py").write_text("def f(:\n  sözdizimi hatası\n")
    r = E.health_check()
    assert "ext_iyi" in r["ok"] and "ext_bozuk" in r["disabled"]
    assert (tmp_path / "agent" / "ext_bozuk.py.disabled").exists()      # devre dışı
    assert not (tmp_path / "agent" / "ext_bozuk.py").exists()
    assert (tmp_path / "agent" / "ext_iyi.py").exists()                 # sağlam kaldı
