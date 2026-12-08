"""Metodoloji motoru artık JS/dinamik/bot-korumalı sayfalar için GERÇEK tarayıcıyı
(Playwright, tools.tarayici) kullanabilir: kind='browser'. Statik curl'ün göremediği
içerik (uçuş/fiyat/SPA) böyle okunur; tarayıcı yoksa (Termux) başarı DEĞİL, dürüstçe
'Actions'ta çalıştır' der — uydurma 'tamamlandı' yok."""
import sys
import types

from agent.method import MethodRunner as M


def _runner():
    return M(client=None, expertise={}, task="deneme")


def _fake_tarayici(ret):
    mod = types.ModuleType("tools.tarayici")
    mod.tarayici_git = lambda url: ret
    sys.modules["tools.tarayici"] = mod


def test_execute_browser_kind_yonlendirir(monkeypatch):
    _fake_tarayici("render edilmiş sayfa: İstanbul-Dalaman 3 uçuş 1850 TL 2100 TL")
    r = _runner()
    obs = r._execute({"kind": "browser", "action": "https://ucus.example/ara", "payload_sent": ""})
    assert obs.kind == "success" and obs.extra.get("rendered") is True
    assert "1850" in obs.body_excerpt


def test_browser_tarayici_yoksa_durust_tirmanma(monkeypatch):
    # Termux: Playwright Android'i desteklemiyor -> başarı değil, Actions öner
    _fake_tarayici("Playwright Android'i (Termux) desteklemiyor; GitHub Actions'ta calistir")
    r = _runner()
    obs = r._exec_browser("https://ucus.example/ara", "")
    assert obs.kind == "no_response" and obs.reason == "browser_unavailable"
    assert "Actions" in obs.detail


def test_browser_gecersiz_url(monkeypatch):
    _fake_tarayici("x")
    r = _runner()
    obs = r._exec_browser("giriş formunu aç", "")
    assert obs.kind == "error_response" and "URL yok" in obs.detail


def test_browser_render_ama_sifir_sonuc(monkeypatch):
    # tarayıcı render etti ama sayfa 0 sonuç gösteriyor -> başarı sayılmaz
    _fake_tarayici("arama tamam: BULUNAN FIYAT SAYISI: 0")
    r = _runner()
    obs = r._exec_browser("https://ucus.example/ara", "")
    assert obs.kind == "error_response" and obs.extra.get("output_zero_result") is True


def test_browser_url_actiondan_cikarilir(monkeypatch):
    got = {}
    mod = types.ModuleType("tools.tarayici")
    def _grab(url):
        got["url"] = url
        return "render: içerik burada gerçek veri 42"
    mod.tarayici_git = _grab
    sys.modules["tools.tarayici"] = mod
    r = _runner()
    obs = r._exec_browser("GET https://site.example/x?q=1 ile aç", "")
    assert got["url"] == "https://site.example/x?q=1" and obs.kind == "success"
