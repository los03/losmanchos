"""Oturum günlüğü: yaz/oku, boot recall, çıkışta özet."""
import importlib
import pytest


@pytest.fixture
def diary(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.diary as D
    importlib.reload(D)
    return D


def test_yaz_oku_ve_recent(diary):
    diary.append_entry("1. gün: testphp tarandı")
    diary.append_entry("2. gün: SQLi bulundu")
    r = diary.recent(1)
    assert "SQLi" in r and "1. gün" not in r      # sadece son
    assert "testphp" in diary.recent(2)


def test_bos_girdi_yazilmaz(diary):
    diary.append_entry("")
    assert diary.recent() == ""


def test_trim_eski_girdileri_atar(diary):
    for i in range(60):
        diary.append_entry(f"girdi {i}")
    r = diary.recent(60)
    assert "girdi 59" in r and "girdi 0" not in r   # eskiler atıldı


def test_boot_recall_bellege_ekler(diary):
    diary.append_entry("dünkü iş: nmap taraması")
    class Mem:
        def __init__(self): self.facts = []
        def add_fact(self, t, confidence=0.4, validated=False): self.facts.append((t, confidence))
    m = Mem()
    out = diary.boot_recall(m)
    assert "nmap" in out
    assert any("GEÇMİŞ OTURUM" in t for t, _ in m.facts)


def test_write_session_summary(diary):
    class Client:
        def complete(self, prompt, system_prompt="", task_type="chat"):
            yield "- testphp tarandı\n- SQLi /artists.php"
    s = diary.write_session_summary(Client(), "Kullanıcı: tara\nAsistan: taradım")
    assert "SQLi" in s and "SQLi" in diary.recent(1)
