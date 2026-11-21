"""Öğrenme: hedefe duyarlı hatırlama + dedup. Ajan ezber değil, bağlam öğrensin.
Kapı agent/memory.py yamasında bunu çalıştırır (test_<ad>.py)."""
import importlib
import pytest


@pytest.fixture
def mem(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "memory_file", tmp_path / "memory.json")
    import agent.memory as M
    importlib.reload(M)
    return M.Memory()


def test_dedup_ayni_not_bir_kez(mem):
    mem.add_fact("SQLi bulundu: /artists.php?artist=")
    mem.add_fact("SQLi bulundu: /artists.php?artist=")
    sem = mem.data["semantic"]
    assert len(sem) == 1 and sem[0]["hits"] == 2


def test_recall_hedefe_ilgili_olani_one_cikarir(mem):
    mem.add_fact("testphp.vulnweb.com SQLi acigi /artists.php?artist= parametresinde")
    mem.add_fact("example.com XSS /search uzerinde")
    for i in range(5):
        mem.add_fact(f"alakasiz not {i}")          # gürültü, daha yeni
    hits = mem.recall("http://testphp.vulnweb.com bug bounty")
    assert hits, "hiç hatırlamadı"
    assert any("testphp" in h and "SQLi" in h for h in hits), hits
    # alakasız olan, daha yeni olmasına rağmen testphp sorgusunda öne geçmemeli
    assert hits[0].startswith("testphp") or "testphp" in hits[0]


def test_recall_ilgili_yoksa_bos_degil(mem):
    mem.add_fact("bir sey ogrendim")
    assert mem.recall("tamamen farkli konu xyz") != []   # en iyi adaylara düşer


def test_summary_query_ile_ilgili_baslik(mem):
    mem.add_fact("testphp.vulnweb.com nginx tespit edildi")
    out = mem.summary(query="testphp.vulnweb.com")
    assert "bu hedefle ilgili" in out and "nginx" in out
    assert "nginx" in mem.summary()   # query'siz de çalışır (geri uyum)
