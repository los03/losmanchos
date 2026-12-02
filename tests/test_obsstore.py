"""Aranabilir gözlem deposu: record/search/get, kademeli erişim, FTS5+LIKE."""
import importlib
import pytest


@pytest.fixture
def store(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.obsstore as O
    importlib.reload(O)
    return O.ObsStore(str(tmp_path / "o.db"))


def test_record_ve_search(store):
    store.record("bulgu", "testphp SQLi /artists.php", "GET ?artist=1' -> hata", target="testphp.vulnweb.com")
    store.record("bulgu", "example XSS /search", "yansıma", target="example.com")
    store.record("karar", "nmap taraması yapıldı", "20 port", target="testphp.vulnweb.com")
    hits = store.search("SQLi testphp")
    assert hits and any("SQLi" in h["summary"] for h in hits)
    # search sadece özet döndürür (düşük token), detail yok
    assert "detail" not in hits[0]


def test_get_tam_detay(store):
    rid = store.record("bulgu", "kısa özet", "ÇOK UZUN TAM DETAY BURADA", target="x")
    full = store.get([rid])
    assert full and full[0]["detail"] == "ÇOK UZUN TAM DETAY BURADA"
    assert store.get([]) == [] and store.get(["abc"]) == []


def test_bos_ozet_kaydedilmez(store):
    assert store.record("x", "") == 0 and store.count() == 0


def test_like_fallback(store, monkeypatch):
    # FTS5'i kapat -> LIKE yolu çalışmalı
    store.fts = False
    store.record("bulgu", "redis açık port 6379", "no auth", target="host")
    hits = store.search("redis")
    assert hits and "redis" in hits[0]["summary"]


def test_search_bos_sorgu(store):
    store.record("x", "bir şey")
    assert store.search("") == []
