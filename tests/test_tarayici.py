"""tools/tarayici.py: gerçek tarayıcı gezintisi. Playwright yoksa nazik; sahte sayfayla delege."""
import os
import types

import pytest

from tools import tarayici as B


@pytest.fixture(autouse=True)
def temiz():
    B._S.update(pw=None, ctx=None, page=None)   # her test taze oturum
    yield
    B._S.update(pw=None, ctx=None, page=None)


class _Loc:
    def __init__(self, n=1):
        self._n = n
        self.clicked = False
        self.filled = None

    def count(self):
        return self._n

    @property
    def first(self):
        return self

    def click(self, **k):
        self.clicked = True

    def fill(self, v, **k):
        self.filled = v


class _Page:
    """Minimal Playwright 'page' taklidi."""
    def __init__(self):
        self.url = "https://example.com/"
        self._title = "Örnek"
        self._body = "merhaba dünya içerik"
        self.goto_url = None
        self._locs = {}

    def goto(self, u, **k):
        self.goto_url = u
        self.url = u

    def title(self):
        return self._title

    def inner_text(self, sel):
        return self._body

    def wait_for_load_state(self, *a, **k):
        self.load_states = getattr(self, "load_states", [])
        if a:
            self.load_states.append(a[0])

    def get_by_role(self, role, name=None):
        return self._locs.get(("role", name), _Loc(0))

    def get_by_text(self, t, exact=False):
        return self._locs.get(("text", t), _Loc(1))

    def get_by_label(self, t):
        return self._locs.get(("label", t), _Loc(0))

    def get_by_placeholder(self, t):
        return self._locs.get(("ph", t), _Loc(0))

    def locator(self, sel):
        return self._locs.get(("css", sel), _Loc(0))


def test_playwright_yoksa_nazik(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")       # guard DNS denetimini atla
    monkeypatch.setenv("LOS_BROWSER_FORCE", "1")         # Android guard'ı atla (bu test import yolunu sınar)
    import builtins
    gercek = builtins.__import__

    def sahte(name, *a, **k):
        if name.startswith("playwright"):
            raise ImportError
        return gercek(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", sahte)
    out = B.tarayici_git("https://example.com")
    assert "playwright yok" in out and "pip install playwright" in out


def test_guard_sema_reddi():
    assert "http" in B.tarayici_git("ftp://x")


def test_git_render_metin(monkeypatch):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    p = _Page()
    monkeypatch.setattr(B, "_ensure", lambda: (p, None))
    out = B.tarayici_git("https://example.com")
    assert p.goto_url == "https://example.com" and "merhaba dünya" in out and "Örnek" in out
    # SPA/dinamik içerik (fiyat vb.) domcontentloaded sonrası dolar: networkidle beklenmeli
    assert "networkidle" in getattr(p, "load_states", [])


def test_git_networkidle_durmazsa_devam(monkeypatch):
    """networkidle gelmezse (sürekli poll eden sayfa) hata vermeden eldeki render döner."""
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    p = _Page()

    def _patlat(*a, **k):
        if a and a[0] == "networkidle":
            raise RuntimeError("timeout")
    p.wait_for_load_state = _patlat
    monkeypatch.setattr(B, "_ensure", lambda: (p, None))
    out = B.tarayici_git("https://example.com")
    assert "merhaba dünya" in out   # yine de içerik döndü


def test_bak_oturum_yok():
    assert "oturumu yok" in B.tarayici_bak()


def test_tikla_delege(monkeypatch):
    p = _Page()
    loc = _Loc(1)
    p._locs[("role", "Giriş")] = loc
    B._S["page"] = p
    out = B.tarayici_tikla("Giriş")
    assert loc.clicked and "example.com" in out


def test_tikla_bulunamadi(monkeypatch):
    p = _Page()
    p.get_by_text = lambda t, exact=False: _Loc(0)   # hiçbir yerde yok
    B._S["page"] = p
    assert "bulunamadi" in B.tarayici_tikla("Yok Böyle")


def test_yaz_delege(monkeypatch):
    p = _Page()
    loc = _Loc(1)
    p._locs[("label", "Kullanıcı")] = loc
    B._S["page"] = p
    out = B.tarayici_yaz("Kullanıcı", "otto")
    assert loc.filled == "otto" and "yazildi" in out


def test_yaz_alan_yok():
    p = _Page()
    B._S["page"] = p
    assert "bulunamadi" in B.tarayici_yaz("Olmayan Alan", "x")


def test_sistem_chromium_bulur(monkeypatch):
    import shutil
    monkeypatch.setattr(shutil, "which", lambda c: "/usr/bin/chromium" if c == "chromium" else None)
    assert B._sistem_chromium() == "/usr/bin/chromium"


def test_ensure_node_ve_chromium_kullanir(tmp_path, monkeypatch):
    """PLAYWRIGHT_NODEJS_PATH boşsa sistem node'u atanır; sistem chromium executable_path olur."""
    monkeypatch.delenv("PLAYWRIGHT_NODEJS_PATH", raising=False)
    monkeypatch.setenv("LOS_BROWSER_FORCE", "1")         # Android guard'ı atla (node+chromium yolunu sınar)
    monkeypatch.setattr(B, "_profil", lambda: str(tmp_path))
    import shutil
    monkeypatch.setattr(shutil, "which",
                        lambda c: {"node": "/usr/bin/node", "chromium": "/usr/bin/chromium"}.get(c))
    kaydi = {}

    class _Ctx:
        pages = []
        def new_page(self):
            return _Page()

    class _Chromium:
        def launch_persistent_context(self, profil, **kw):
            kaydi.update(profil=profil, kw=kw)
            return _Ctx()

    class _PW:
        chromium = _Chromium()
        def stop(self):
            pass

    class _SP:
        def start(self):
            return _PW()

    import builtins
    gercek = builtins.__import__

    def sahte(name, *a, **k):
        if name == "playwright.sync_api":
            m = types.ModuleType("playwright.sync_api")
            m.sync_playwright = lambda: _SP()
            return m
        return gercek(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", sahte)
    page, hata = B._ensure()
    assert hata is None and page is not None
    assert os.environ.get("PLAYWRIGHT_NODEJS_PATH") == "/usr/bin/node"
    assert kaydi["kw"].get("executable_path") == "/usr/bin/chromium"


def test_kapat():
    kapandi = {"ctx": False, "pw": False}
    B._S["ctx"] = types.SimpleNamespace(close=lambda: kapandi.update(ctx=True))
    B._S["pw"] = types.SimpleNamespace(stop=lambda: kapandi.update(pw=True))
    B._S["page"] = object()
    out = B.tarayici_kapat()
    assert kapandi["ctx"] and kapandi["pw"] and B._S["page"] is None and "kapatildi" in out


def test_tarayici_giris_kimlik_yoksa_nasil_eklenecegini_soyler(monkeypatch, tmp_path):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    out = B.tarayici_giris("ornek.com")
    assert "kayitli giris yok" in out and "sitelogin ekle ornek.com" in out


def test_tarayici_giris_kayitli_kimlikle_girer(monkeypatch, tmp_path):
    monkeypatch.setenv("LOS_WEB_ALLOW_LOCAL", "1")
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    from agent import sitelogin
    sitelogin.ekle("ornek.com", "kullanici1", "parola1", base=tmp_path)

    class _L:
        def __init__(self, n): self._n = n; self.first = self; self.filled = None
        def count(self): return self._n
        def fill(self, v, **k): self.filled = v
        def click(self, **k): pass
    pw = _L(1); usr = _L(1); sub = _L(1)

    class _P:
        url = "https://ornek.com/login"; _title = "Giriş"; _body = "panel"
        def goto(self, u, **k): self.url = u
        def title(self): return self._title
        def inner_text(self, s): return self._body
        def wait_for_load_state(self, *a, **k): pass
        def locator(self, sel):
            if "password" in sel: return pw
            if sel in ("input[type=email]",): return usr
            if "submit" in sel: return sub
            return _L(0)
    p = _P()
    monkeypatch.setattr(B, "_ensure", lambda: (p, None))
    out = B.tarayici_giris("ornek.com")
    assert "giris yapildi" in out and pw.filled == "parola1" and usr.filled == "kullanici1"
    # parola çıktıya sızmaz
    assert "parola1" not in out
