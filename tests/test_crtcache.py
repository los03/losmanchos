"""crtcache birim testleri: crt.sh subdomain TTL önbelleği."""
import pytest
from agent import crtcache as C


@pytest.fixture(autouse=True)
def temiz():
    C.clear()
    yield
    C.clear()


def test_put_get_set_doner():
    C.put("Example.COM", {"a.example.com", "b.example.com"})
    got = C.get("example.com")           # büyük/küçük harf duyarsız
    assert got == {"a.example.com", "b.example.com"}


def test_bos_set_basari_ama_sonuc_yok():
    C.put("x.com", set())
    assert C.get("x.com") == set()       # None değil (başarılı ama boş)


def test_yok_none():
    assert C.get("hic.com") is None


def test_ttl_dolunca_none(monkeypatch):
    C.put("y.com", {"s.y.com"})
    monkeypatch.setattr(C, "TTL", 0)     # anında bayatlar
    assert C.get("y.com") is None


def test_clear():
    C.put("z.com", {"s"})
    C.clear()
    assert C.get("z.com") is None


def test_get_kopya_doner():
    C.put("k.com", {"a"})
    s = C.get("k.com"); s.add("sonradan")
    assert C.get("k.com") == {"a"}       # içsel kayıt mutasyona uğramadı
