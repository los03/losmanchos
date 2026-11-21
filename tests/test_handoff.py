import subprocess
import importlib
from pathlib import Path


def _repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "a.py").write_text("x = 1\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-qm", "ilk"], check=True)


def _load(tmp_path):
    import agent.handoff as h
    importlib.reload(h)
    h.BASE = tmp_path
    h.FILE = tmp_path / "HANDOFF.md"
    return h


def test_yarim_is_commitlenir_ve_okunur(tmp_path):
    _repo(tmp_path)
    h = _load(tmp_path)
    h.start("deneme gorevi")
    h.note("ilk adim bitti")
    (tmp_path / "a.py").write_text("x = 2\n")
    ok, _ = h.checkpoint("yarim kaldi")
    assert ok
    s = h.status_text()
    assert "deneme gorevi" in s and "ilk adim bitti" in s and "a.py" in s and "YARIM" in s
    log = subprocess.run(["git", "-C", str(tmp_path), "log", "--format=%s"],
                         capture_output=True, text=True).stdout
    assert "WIP: yarim kaldi" in log


def test_done_kapatir(tmp_path):
    _repo(tmp_path)
    h = _load(tmp_path)
    h.start("g")
    h.done("bitti")
    assert h.status_text() == ""
    assert "bitti" in (tmp_path / "HANDOFF.md").read_text()
