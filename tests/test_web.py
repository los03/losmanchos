"""tools/web.py: dış dünya — web oku/önizle/aç. SSRF reddi, bağımsız HTML→metin, nazik fallback."""
import subprocess
import types

from tools import web as W


# ------------------------------------------------------------------- guard/SSRF
def test_guard_sema_reddi():
    _, hata = W._guard("ftp://x/y")
    assert "http" in hata


def test_guard_sema_ekler(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")        # DNS denetimini atla
    u, hata = W._guard("example.com")
    assert hata is None and u == "https://example.com"


def test_guard_ssrf_dahili_reddeder(monkeypatch):
    monkeypatch.delenv("LOS_WEB_ALLOW_LOCAL", raising=False)
    import socket
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda *a, **k: [(2, 1, 6, "", ("127.0.0.1", 80))])
    u, hata = W._guard("http://gizli.local")
    assert u is None and "SSRF" in hata


def test_guard_ssrf_acik_adrese_izin(monkeypatch):
    monkeypatch.delenv("LOS_WEB_ALLOW_LOCAL", raising=False)
    import socket
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))])
    u, hata = W._guard("https://example.com")
    assert hata is None and u.startswith("https://")


def test_allow_local_ssrf_atlanir(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    u, hata = W._guard("http://127.0.0.1:8080/x")
    assert hata is None and u.startswith("http://127.0.0.1")


# ------------------------------------------------------------------- html2metin
def test_html2metin_script_atar_etiket_siler():
    h = "<html><head><title>T</title></head><body><script>bad()</script><p>Merhaba &amp; selam</p></body></html>"
    m = W._html2metin(h)
    assert "Merhaba & selam" in m and "bad()" not in m and "<" not in m


# ------------------------------------------------------------------- web_getir
def test_web_getir_metin(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    monkeypatch.setattr(W, "_cek", lambda u: ("<p>Satir bir</p><p>Satir iki</p>", None))
    out = W.web_getir("example.com")
    assert "Satir bir" in out and "Satir iki" in out


def test_web_getir_kirpar(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    monkeypatch.setattr(W, "_cek", lambda u: ("x" * 9000, None))
    out = W.web_getir("example.com", en=500)
    assert "kirpildi" in out and len(out) < 700


def test_web_getir_hata_nazik(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    monkeypatch.setattr(W, "_cek", lambda u: (None, "timeout"))
    assert "cekilemedi" in W.web_getir("example.com")


def test_cek_httpx_yoksa_curl_yoksa(monkeypatch):
    import builtins
    gercek = builtins.__import__

    def sahte(name, *a, **k):
        if name == "httpx":
            raise ImportError
        return gercek(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", sahte)
    monkeypatch.setattr(W.shutil, "which", lambda c: None)
    _, hata = W._cek("https://x")
    assert "yok" in hata


# ------------------------------------------------------------------- web_baslik
def test_web_baslik(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    html = ('<title>Los Manchos</title>'
            '<meta name="description" content="oto ajan">')
    monkeypatch.setattr(W, "_cek", lambda u: (html, None))
    out = W.web_baslik("example.com")
    assert "Los Manchos" in out and "oto ajan" in out


# ------------------------------------------------------------------- web_ac
def test_web_ac_termux_ozetli(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    monkeypatch.setattr(W.shutil, "which", lambda c: "/x/" + c if c == "termux-open-url" else None)
    calls = {}
    monkeypatch.setattr(subprocess, "run",
                        lambda cmd, **k: calls.update(cmd=cmd) or types.SimpleNamespace(returncode=0))
    monkeypatch.setattr(W, "_cek", lambda u: ("<title>Los</title><p>oto ajan sayfasi</p>", None))
    out = W.web_ac("https://example.com")                      # varsayılan: ozetle=True
    assert "telefon tarayicisinda acildi" in out and calls["cmd"][0] == "termux-open-url"
    assert "başlık: Los" in out and "oto ajan sayfasi" in out  # ajan ne açtığını BİLİR


def test_web_ac_ozetsiz(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    monkeypatch.setattr(W.shutil, "which", lambda c: "/x/" + c if c == "termux-open-url" else None)
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: types.SimpleNamespace(returncode=0))
    cek = {"n": 0}
    monkeypatch.setattr(W, "_cek", lambda u: cek.update(n=cek["n"] + 1) or ("x", None))
    out = W.web_ac("https://example.com", ozetle=False)
    assert "acildi" in out and "özet" not in out and cek["n"] == 0  # ozetle=False -> çekme yok


def test_web_ac_gui_yok_ama_okur(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    monkeypatch.setattr(W.shutil, "which", lambda c: None)
    monkeypatch.setattr(W, "_cek", lambda u: ("<title>T</title><p>icerik</p>", None))
    out = W.web_ac("https://example.com")
    assert "gui" in out and "icerik" in out                    # açamasa da içeriği okur
