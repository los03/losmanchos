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


def test_full_search_birlesik(monkeypatch):
    monkeypatch.setattr(W, "_http_get",
                        lambda url, timeout=10: json.dumps({"items": []}))
    out = W.full_search("q")
    assert "GitHub" in out
