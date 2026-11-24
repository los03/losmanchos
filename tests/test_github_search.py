"""tools/github_search birim testleri: gh ile depo arama (subprocess monkeypatch)."""
import json
from tools import github_search as G


class _R:
    def __init__(self, rc, out="", err=""):
        self.returncode = rc; self.stdout = out; self.stderr = err


def test_search_sonuclari(monkeypatch):
    repos = [{"fullName": "a/b", "description": "araç", "stargazersCount": 120,
              "language": "Python", "updatedAt": "2024"}]
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _R(0, json.dumps(repos)))
    out = G.github_search("agent", language="python")
    assert "a/b" in out and "120" in out and "araç" in out


def test_search_bos(monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _R(0, "[]"))
    assert "bulunamadi" in G.github_search("xyz")


def test_search_gh_hata(monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _R(1, "", "rate limit"))
    assert "gh search hata" in G.github_search("x")


def test_search_gh_yok(monkeypatch):
    import subprocess
    def boom(*a, **k): raise FileNotFoundError()
    monkeypatch.setattr(subprocess, "run", boom)
    out = G.github_search("x")
    assert "gh komutu yok" in out
