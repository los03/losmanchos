"""Hafıza hijyeni: doğrulanmış dersler korunur, düşük değerli notlar budanır."""
import importlib
import pytest


@pytest.fixture
def mem(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "memory_file", tmp_path / "m.json")
    import agent.memory as M
    importlib.reload(M)
    return M.Memory()


def test_cap_altinda_budamaz(mem):
    for i in range(10):
        mem.add_fact(f"not {i}")
    assert mem.prune(soft_cap=150) == 0


def test_dersler_korunur_dusukler_budanir(mem):
    for i in range(20):
        mem.add_lesson(f"DERS {i}")          # doğrulanmış, korunmalı
    for i in range(200):
        mem.add_fact(f"dusuk not {i}", confidence=0.2)
    dropped = mem.prune(soft_cap=50)
    assert dropped > 0
    texts = [f["text"] for f in mem.data["semantic"]]
    assert all(f"DERS {i}" in texts for i in range(20))   # tüm dersler duruyor
    assert len(mem.data["semantic"]) <= 50 + 20           # cap + korunan dersler


def test_yuksek_guven_dusuk_guvenden_once_kalir(mem):
    # 200-kap karışmasın diye <200 not; prune puanlaması yüksek güveni tutmalı
    mem.add_fact("yuksek guvenli not", confidence=0.9)
    for i in range(40):
        mem.add_fact(f"dusuk {i}", confidence=0.1)
    mem.prune(soft_cap=10)
    assert "yuksek guvenli not" in [f["text"] for f in mem.data["semantic"]]
