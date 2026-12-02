"""plugins birim testleri: komut/hook kaydı + plugin yükleme."""
import pytest
from agent import plugins as P


@pytest.fixture(autouse=True)
def temiz():
    P._registered_commands.clear()
    P._registered_hooks.clear()
    yield
    P._registered_commands.clear()
    P._registered_hooks.clear()


def test_register_ve_get_commands():
    f = lambda: "x"
    P.register_command("selam", f)
    assert P.get_commands()["selam"] is f


def test_hook_cagirilir_ve_istisna_yutulur():
    got = []
    def patlar(**k): raise RuntimeError("boom")
    P.register_hook("ev", patlar)
    P.register_hook("ev", lambda **k: got.append(k.get("n")))
    P.call_hook("ev", n=5)
    assert got == [5]                 # patlayan hook diğerini engellemez


def test_call_hook_bilinmeyen_sessiz():
    P.call_hook("hic-yok")            # çökmemeli


def test_load_plugins(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "PLUGINS_DIR", tmp_path)
    (tmp_path / "eklenti.py").write_text(
        "def register(agent):\n"
        "    from agent import plugins\n"
        "    plugins.register_command('x', lambda: 1)\n",
        encoding="utf-8")
    (tmp_path / "_gizli.py").write_text("raise RuntimeError('yüklenmemeli')\n", encoding="utf-8")
    P.load_plugins(agent=None)
    assert "x" in P.get_commands()     # _ ile başlayan atlandı, diğeri yüklendi


def test_load_plugins_bozuk_eklenti_cokmez(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "PLUGINS_DIR", tmp_path)
    (tmp_path / "kirik.py").write_text("bu bozuk python (((\n", encoding="utf-8")
    P.load_plugins(agent=None)         # hata yutulmalı, çökme yok
