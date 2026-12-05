"""web_search birim testleri: GitHub/Wikipedia/DuckDuckGo ayrıştırma.

_http_get monkeypatch ile sahte yanıt verilir (ağ yok); parse/biçimleme ve
başarısızlık yolları doğrulanır."""
import json
from agent import web_search as W


def test_github_sonuclari(monkeypatch):
    payload = json.dumps({"items": [
        {"full_name": "a/b", "stargazers_count": 10, "description": "açıklama"},
        {"full_name": "c/d", "stargazers_count": 5, "description": None},
    ]})
    monkeypatch.setattr(W, "_http_get", lambda url, timeout=10: payload)
    out = W.search_github("agent")
    assert "### GitHub: agent" in out and "a/b" in out and "★10" in out and "açıklama" in out


def test_github_basarisiz(monkeypatch):
    monkeypatch.setattr(W, "_http_get", lambda url, timeout=10: None)
    assert "basarisiz" in W.search_github("x")


def test_github_bos_sonuc(monkeypatch):
    monkeypatch.setattr(W, "_http_get", lambda url, timeout=10: json.dumps({"items": []}))
    assert "sonuc yok" in W.search_github("xyz")


def test_github_bozuk_json(monkeypatch):
    monkeypatch.setattr(W, "_http_get", lambda url, timeout=10: "bozuk {")
    assert "parse hata" in W.search_github("x")


def test_web_wikipedia(monkeypatch):
    wiki = json.dumps({"query": {"search": [
        {"title": "Python", "snippet": "bir <b>dil</b> hakkında"},
    ]}})
    monkeypatch.setattr(W, "_http_get",
                        lambda url, timeout=10: wiki if "wikipedia" in url else None)
    out = W.search_web("python")
    assert "### Wikipedia: python" in out and "Python" in out
    assert "<b>" not in out and "bir dil hakkında" in out   # HTML etiketleri temizlendi


def test_web_ddg_fallback(monkeypatch):
    html = '<a class="result-link" href="http://x.com/p">Başlık</a>'
    def fake(url, timeout=10):
        if "wikipedia" in url:
            return json.dumps({"query": {"search": []}})   # wiki boş
        return html
    monkeypatch.setattr(W, "_http_get", fake)
    out = W.search_web("sorgu")
    assert "### Web: sorgu" in out and "Başlık" in out and "http://x.com/p" in out


def test_web_hic_sonuc(monkeypatch):
    monkeypatch.setattr(W, "_http_get", lambda url, timeout=10: None)
    assert "sonuc yok" in W.search_web("hiç")


def test_http_get_retry(monkeypatch):
    """Gecici ag hatasinda _http_get yeniden dener (2 hata + 1 basari)."""
    import urllib.request as U
    calls = {"n": 0}

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"OK-GOVDE"

    def fake_urlopen(req, timeout=10):
        calls["n"] += 1
        if calls["n"] < 3:
            raise OSError("gecici ag hatasi")
        return _Resp()

    monkeypatch.setattr(U, "urlopen", fake_urlopen)
    monkeypatch.setattr(W.time, "sleep", lambda s: None)
    out = W._http_get("http://x", timeout=1, retries=2)
    assert out == "OK-GOVDE" and calls["n"] == 3


def test_http_get_retry_hepsi_basarisiz(monkeypatch):
    import urllib.request as U
    monkeypatch.setattr(U, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    monkeypatch.setattr(W.time, "sleep", lambda s: None)
    assert W._http_get("http://x", retries=2) is None


def test_web_ddg_href_once(monkeypatch):
    """DDG HTML'i href'i class'tan ONCE koysa da genel yedek regex yakalar."""
    html = '<a href="https://y.com/p" class="result-link">İkinci Düzen</a>'

    def fake(url, timeout=10):
        return json.dumps({"query": {"search": []}}) if "wikipedia" in url else html

    monkeypatch.setattr(W, "_http_get", fake)
    out = W.search_web("q")
    assert "### Web: q" in out and "İkinci Düzen" in out and "https://y.com/p" in out


def test_full_search_birlesik(monkeypatch):
    monkeypatch.setattr(W, "_http_get",
                        lambda url, timeout=10: json.dumps({"items": []}))
    out = W.full_search("q")
    assert "GitHub" in out
