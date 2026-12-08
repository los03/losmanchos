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


# --- #3 doğrulanmış/güven-skorlu bellek ---

def test_ders_yuksek_guven_nottan_once(mem):
    mem.add_fact("belirsiz model notu testphp hakkında", confidence=0.3)
    mem.add_lesson("testphp SQLi /artists.php?artist= DOĞRULANDI")
    hits = mem.recall("testphp bug bounty")
    assert hits[0].startswith("testphp SQLi") or "DOĞRULANDI" in hits[0]   # ders önce


def test_tekrar_gozlem_guveni_artirir(mem):
    mem.add_fact("x açığı var", confidence=0.3)
    e = mem.data["semantic"][0]; c0 = e["confidence"]
    mem.add_fact("x açığı var")
    assert mem.data["semantic"][0]["confidence"] > c0   # tekrar -> güven arttı


def test_add_lesson_validated_isaretler(mem):
    mem.add_lesson("kesin ders")
    e = mem.data["semantic"][0]
    assert e["validated"] is True and e["confidence"] == 1.0


def test_eski_add_fact_geriuyumlu(mem):
    mem.add_fact("sade not")       # confidence/validated vermeden
    e = mem.data["semantic"][0]
    assert e["confidence"] == 0.4 and e["validated"] is False


def test_recall_require_relevant_alakasizi_atar():
    """require_relevant: ilgili (ortak kelime) yoksa BOŞ döner — her göreve
    alakasız 'güvenli/yeni' not enjekte edilip token/gürültü yaratmasın."""
    from agent.memory import Memory
    m = Memory()
    m.data["semantic"] = [
        {"text": "uçuş arama skyscanner engelliyor", "confidence": 0.9, "hits": 3, "ts": 2},
        {"text": "nmap 1000 porta kadar iyi", "confidence": 1.0, "hits": 5, "ts": 1},
    ]
    # ilgili sorgu -> döner
    assert any("skyscanner" in t for t in m.recall("skyscanner uçuş", require_relevant=True))
    # alakasız + require_relevant -> boş
    assert m.recall("kahve tarifi nasıl", require_relevant=True) == []
    # fallback (varsayılan) korunur
    assert m.recall("kahve tarifi nasıl") != []
    # summary(query) alakasızsa semantic blok eklemez
    s = m.summary("kahve tarifi nasıl")
    assert "skyscanner" not in s and "nmap" not in s
