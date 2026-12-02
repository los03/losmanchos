import os
import shutil
import subprocess
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]


def _g(repo, *a):
    return subprocess.run([*GIT, "-C", str(repo), *a], capture_output=True, text=True)


def _mini_repo(tmp_path):
    r = tmp_path / "r"
    (r / "agent").mkdir(parents=True)
    shutil.copy(ROOT / "guard.py", r / "guard.py")
    shutil.copy(ROOT / "agent" / "handoff.py", r / "agent" / "handoff.py")
    (r / "agent" / "__init__.py").write_text("")
    (r / "losmanchos.py").write_text("print('iyi surum')\n")
    (r / ".gitignore").write_text("state/\n")
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    _g(r, "add", "-A")
    _g(r, "commit", "-qm", "iyi")
    return r


ENV = {**os.environ, "LOS_GUARD_LLM": "0", "LOS_GUARD_SMOKE": "import sys",
       "LOS_GUARD_GOOD_AFTER": "9999"}


def test_cokunce_los_good_a_doner(tmp_path):
    r = _mini_repo(tmp_path)
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=ENV, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0
    assert _g(r, "rev-parse", "-q", "--verify", "refs/tags/los-good").returncode == 0

    (r / "losmanchos.py").write_text("raise RuntimeError('boom')\n")
    _g(r, "commit", "-qam", "evrim: bozuk")
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=ENV, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    assert "iyi surum" in (r / "losmanchos.py").read_text()
    assert _g(r, "branch", "--list", "crashed/*").stdout.strip()
    assert "ÇÖKME" in (r / "HANDOFF.md").read_text()


def test_kullanici_cikisi_dongu_acmaz(tmp_path):
    r = _mini_repo(tmp_path)
    (r / "losmanchos.py").write_text("import sys; sys.exit(1)\n")
    _g(r, "commit", "-qam", "x")
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=ENV, capture_output=True, text=True, timeout=30)
    assert p.returncode == 1 and "çöktü" not in p.stderr


def _load_guard(r):
    spec = importlib.util.spec_from_file_location("guard_t", r / "guard.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_llm_onarimi_basarili_ve_basarisiz(tmp_path, monkeypatch):
    r = _mini_repo(tmp_path)
    monkeypatch.setenv("LOS_GUARD_LLM", "1")
    monkeypatch.setenv("LOS_GUARD_SMOKE", "import sys")
    g = _load_guard(r)
    g.USE_LLM = True
    (r / "mod.py").write_text("def f():\n    return 1 / 0\n\nprint('x' * 80)\n")
    _g(r, "add", "-A"); _g(r, "commit", "-qm", "mod")
    tail = ['File "%s", line 2, in f' % (r / "mod.py"), "ZeroDivisionError: division by zero"]
    assert g.failing_file(tail) == "mod.py"

    g.ask_fix = lambda p: "```python\ndef f():\n    return 1\n\nprint('x' * 80)\n```"
    assert g.repair("sig", "mod.py", tail) is True
    assert "return 1\n" in (r / "mod.py").read_text()
    assert "guard: otomatik düzeltme" in _g(r, "log", "--format=%s").stdout

    g.ask_fix = lambda p: "```python\ndef f(:\n```"        # sözdizimi hatalı
    assert g.repair("sig2", "mod.py", tail) is False
    assert g.repair("sig3", "guard.py", tail) is False       # hakem dosyasına dokunulmaz


# --- takılma (hang) bekçisi ---

def _hang_repo(tmp_path):
    r = _mini_repo(tmp_path)
    shutil.copy(ROOT / "agent" / "heartbeat.py", r / "agent" / "heartbeat.py")
    _g(r, "add", "-A"); _g(r, "commit", "-qm", "hb")
    return r


def test_takilma_yakalanir_ve_los_gooda_doner(tmp_path):
    r = _hang_repo(tmp_path)
    env = {**ENV, "LOS_GUARD_HANG": "1.5"}
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    (r / "losmanchos.py").write_text(
        "from agent import heartbeat\n"
        "def sonsuz():\n"
        "    heartbeat.busy('test')\n"
        "    while True:\n"
        "        pass\n"
        "sonsuz()\n")
    _g(r, "commit", "-qam", "evrim: takilan")
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=env, capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr
    assert "takıldı" in p.stderr
    assert "Current thread" in p.stderr or "Thread 0x" in p.stderr   # yığın dökümü alındı
    assert "iyi surum" in (r / "losmanchos.py").read_text()
    h = (r / "HANDOFF.md").read_text()
    assert "TAKILMA HANG|" in h, h


def test_idle_iken_takilma_sayilmaz(tmp_path):
    r = _hang_repo(tmp_path)
    (r / "losmanchos.py").write_text(
        "import time\nfrom agent import heartbeat\n"
        "heartbeat.idle('prompt')\ntime.sleep(4)\nprint('bitti')\n")
    _g(r, "commit", "-qam", "idle")
    env = {**ENV, "LOS_GUARD_HANG": "1"}
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0 and "takıldı" not in p.stderr, p.stderr


def test_is_hung_ve_imza(tmp_path):
    r = _mini_repo(tmp_path)
    g = _load_guard(r)
    hb = {"pid": 7, "state": "busy", "ts": 100.0}
    assert g.is_hung(hb, 7, now=200.0, limit=50)
    assert not g.is_hung(hb, 8, now=200.0, limit=50)          # başka süreç (eski dosya)
    assert not g.is_hung({**hb, "state": "idle"}, 7, now=200.0, limit=50)
    assert not g.is_hung(hb, 7, now=120.0, limit=50)
    assert not g.is_hung(hb, 7, now=200.0, limit=0)            # kapalı
    assert not g.is_hung(None, 7)
    dump = ["Fatal Python error: x", "",
            "Current thread 0x0001 (most recent call first):",
            f'  File "{r}/agent/foo.py", line 9 in spin',
            f'  File "{r}/losmanchos.py", line 3 in <module>']
    assert g.signature(dump) == "HANG|foo.py:9 in spin"
    assert g.failing_file(dump) == "agent/foo.py"
