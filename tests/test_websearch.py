"""tools/websearch birim testleri: DuckDuckGo HTML ayrıştırma + biçimleme."""
from tools import websearch as W


class _Resp:
    def __init__(self, text): self.text = text
    def raise_for_status(self): pass


HTML = (
    '<a class="result__a" href="http://a.com">Başlık <b>Bir</b></a>'
    '<a class="result__snippet">özet bir</a>'
    '<a class="result__a" href="http://b.com">Başlık İki</a>'
    '<a class="result__snippet">özet <i>iki</i></a>'
)


def test_search_ayristirir(monkeypatch):
    import httpx
    monkeypatch.setattr(httpx, "get", lambda url, **k: _Resp(HTML))
    res = W.search("sorgu")
    assert len(res) == 2
    assert res[0]["url"] == "http://a.com"
    assert res[0]["title"] == "Başlık Bir"       # HTML etiketleri temizlendi
    assert res[0]["snippet"] == "özet bir"


def test_search_max_results(monkeypatch):
    import httpx
    monkeypatch.setattr(httpx, "get", lambda url, **k: _Resp(HTML))
    assert len(W.search("x", max_results=1)) == 1


def test_search_bos_sorgu():
    assert W.search("") == []


def test_search_istisna_bos(monkeypatch):
    import httpx
    def boom(url, **k): raise RuntimeError("ağ")
    monkeypatch.setattr(httpx, "get", boom)
    assert W.search("x") == []


def test_format_results():
    res = [{"title": "T", "url": "http://u", "snippet": "S" * 200}]
    out = W.format_results(res)
    assert "1. T" in out and "http://u" in out and len([l for l in out if l]) > 0


def test_format_bos():
    assert "sonuç yok" in W.format_results([])
