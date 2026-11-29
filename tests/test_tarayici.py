"""tools/tarayici.py: gerçek tarayıcı gezintisi. Playwright yoksa nazik; sahte sayfayla delege."""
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
        pass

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


def test_kapat():
    kapandi = {"ctx": False, "pw": False}
    B._S["ctx"] = types.SimpleNamespace(close=lambda: kapandi.update(ctx=True))
    B._S["pw"] = types.SimpleNamespace(stop=lambda: kapandi.update(pw=True))
    B._S["page"] = object()
    out = B.tarayici_kapat()
    assert kapandi["ctx"] and kapandi["pw"] and B._S["page"] is None and "kapatildi" in out
