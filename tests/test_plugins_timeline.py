"""agent/plugins.py (komut/hook kaydı, yükleyici) ve agent/timeline.py (kalıcı olay günlüğü)."""
import importlib
import pytest


@pytest.fixture
def plug(tmp_path, monkeypatch):
    import agent.plugins as P
    importlib.reload(P)
    monkeypatch.setattr(P, "PLUGINS_DIR", tmp_path)
    P._registered_commands.clear()
    P._registered_hooks.clear()
    return P


def test_komut_kaydi(plug):
    plug.register_command("selam", lambda: "merhaba")
    assert plug.get_commands()["selam"]() == "merhaba"


def test_hook_sirayla_calisir_ve_hata_yutulur(plug):
    got = []
    plug.register_hook("h", lambda **kw: got.append(("ilk", kw)))
    plug.register_hook("h", lambda **kw: (_ for _ in ()).throw(RuntimeError("x")))
    plug.register_hook("h", lambda **kw: got.append(("son", kw)))
    plug.call_hook("h", a=1)
    assert got == [("ilk", {"a": 1}), ("son", {"a": 1})]
    plug.call_hook("kayitsiz")                      # sessiz


def test_load_plugins_register_cagirir_alt_cizgiyi_ve_bozugu_atlar(plug, tmp_path):
    (tmp_path / "iyi.py").write_text("def register(agent):\n    agent.append('iyi')\n")
    (tmp_path / "_gizli.py").write_text("def register(agent):\n    agent.append('gizli')\n")
    (tmp_path / "bozuk.py").write_text("def register(agent:\n")
    (tmp_path / "registersiz.py").write_text("X = 1\n")
    agent = []
    plug.load_plugins(agent)
    assert agent == ["iyi"]


@pytest.fixture
def tl(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.timeline as T
    importlib.reload(T)
    return T


def test_timeline_ekle_goster_ikonlar(tl):
    t = tl.Timeline()
    assert t.show() == "(timeline boş)"
    t.add("user", "merhaba")
    t.add("err", "patladi")
    t.add("bilinmeyen", "x")
    out = t.show()
    assert "[U]  merhaba" in out and "[X]  patladi" in out and "[.]  x" in out


def test_timeline_kalicilik_kesme_ve_sinir(tl):
    t = tl.Timeline()
    t.add("cmd", "y" * 500)
    assert len(tl.Timeline().events[0]["text"]) == 300
    for i in range(210):
        t.add("ok", str(i))
    assert len(t.events) == 200 and t.events[0]["text"] == "10"
    assert len(t.show(5).splitlines()) == 5


def test_timeline_clear_ve_bozuk_dosya(tl, tmp_path):
    t = tl.Timeline()
    t.add("ok", "a")
    t.clear()
    assert t.events == [] and not (tmp_path / "timeline.json").exists()
    (tmp_path / "timeline.json").write_text("{bozuk")
    assert tl.Timeline().events == []
