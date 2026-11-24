"""losmanchos._self_update: açılışta GitHub'dan otomatik güncelleme.

GÜVENLİK/DAVRANIŞ: döngü koruması (LOS_UPDATED), kapatma (LOS_AUTOUPDATE=0),
yerel değişiklik varsa dokunma, güncel ise re-exec yok, geride ise ff-pull + re-exec,
ff-only başarısızsa dokunma. (subprocess.run ve os.execv mock'lu — gerçek git/exec yok.)"""
import os
import subprocess
import pytest
import losmanchos as L


class _R:
    def __init__(self, rc=0, out="", err=""):
        self.returncode = rc; self.stdout = out; self.stderr = err


@pytest.fixture
def repo(tmp_path):
    (tmp_path / ".git").mkdir()        # .git var gibi davran
    return str(tmp_path)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("LOS_UPDATED", raising=False)
    monkeypatch.delenv("LOS_AUTOUPDATE", raising=False)


def _wire(monkeypatch, responses):
    """git komutlarını ilk kelimeye göre yanıtla; execv çağrısını yakala."""
    calls = {"exec": False, "git": []}
    def fake_run(cmd, *a, **k):
        sub = cmd[1] if len(cmd) > 1 else ""
        calls["git"].append(sub)
        return responses.get(sub, _R(0, ""))
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(os, "execv", lambda *a, **k: calls.__setitem__("exec", True))
    return calls


def test_updated_guard_erken_cikar(repo, monkeypatch):
    monkeypatch.setenv("LOS_UPDATED", "1")
    def boom(*a, **k): raise AssertionError("git çağrılmamalı")
    monkeypatch.setattr(subprocess, "run", boom)
    L._self_update(root=repo)          # hiç git çağırmadan döner


def test_autoupdate_kapali(repo, monkeypatch):
    monkeypatch.setenv("LOS_AUTOUPDATE", "0")
    def boom(*a, **k): raise AssertionError("git çağrılmamalı")
    monkeypatch.setattr(subprocess, "run", boom)
    L._self_update(root=repo)


def test_git_yoksa_cikar(tmp_path, monkeypatch):
    def boom(*a, **k): raise AssertionError("git çağrılmamalı")
    monkeypatch.setattr(subprocess, "run", boom)
    L._self_update(root=str(tmp_path))  # .git yok -> erken çık


def test_yerel_degisiklik_varsa_dokunmaz(repo, monkeypatch):
    calls = _wire(monkeypatch, {"status": _R(0, " M agent/x.py\n")})
    L._self_update(root=repo)
    assert calls["exec"] is False
    assert "pull" not in calls["git"]   # kirli ağaç -> pull YOK


def test_guncelse_reexec_yok(repo, monkeypatch):
    calls = _wire(monkeypatch, {
        "status": _R(0, ""), "fetch": _R(0), "rev-list": _R(0, "0\n"),
    })
    L._self_update(root=repo)
    assert calls["exec"] is False
    assert "pull" not in calls["git"]   # zaten güncel


def test_geride_ise_pull_ve_reexec(repo, monkeypatch):
    calls = _wire(monkeypatch, {
        "status": _R(0, ""), "fetch": _R(0), "rev-list": _R(0, "3\n"),
        "pull": _R(0), "rev-parse": _R(0, "abc1234\n"),
    })
    L._self_update(root=repo)
    assert "pull" in calls["git"]
    assert calls["exec"] is True        # yeni kod geldi -> yeniden başlat


def test_ff_only_basarisizsa_dokunmaz(repo, monkeypatch):
    calls = _wire(monkeypatch, {
        "status": _R(0, ""), "fetch": _R(0), "rev-list": _R(0, "2\n"),
        "pull": _R(1, "", "Not possible to fast-forward"),
    })
    L._self_update(root=repo)
    assert calls["exec"] is False       # ff değil -> re-exec YOK (çakışma riski alınmaz)


def test_fetch_basarisiz_sessiz(repo, monkeypatch):
    calls = _wire(monkeypatch, {"status": _R(0, ""), "fetch": _R(1, "", "ağ yok")})
    L._self_update(root=repo)
    assert calls["exec"] is False and "pull" not in calls["git"]
