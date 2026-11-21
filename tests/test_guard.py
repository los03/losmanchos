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


# --- hang izleme ---------------------------------------------------------

def test_is_hung_idle_ve_busy(tmp_path):
    g = _load_guard(_mini_repo(tmp_path))
    import time as _t
    g.HB_FILE = tmp_path / "hb"
    g.HB_FILE.write_text(f"busy {_t.time() - 100:.3f}")
    assert g.is_hung(limit=50) is True
    assert g.is_hung(limit=500) is False
    assert g.is_hung(limit=0) is False  # kapalı
    g.HB_FILE.write_text(f"idle {_t.time() - 9999:.3f}")
    assert g.is_hung(limit=50) is False  # girdi beklemek hang değil
    g.HB_FILE.unlink()
    assert g.is_hung(limit=50) is False  # dosya yok


def test_hang_traceback_imza_ve_dosya(tmp_path):
    r = _mini_repo(tmp_path)
    g = _load_guard(r)
    dump = ["Current thread 0x1 (most recent call first):",
            f'  File "{r}/agent/foo.py", line 7 in inner',
            f'  File "{r}/losmanchos.py", line 3 in main',
            "Thread 0x2 (most recent call first):",
            '  File "/usr/lib/python3/threading.py", line 1 in wait']
    tb = g.hang_traceback(dump, 612)
    assert tb[0].startswith("Traceback")
    assert "foo.py" in g.signature(tb) and "HangError" in g.signature(tb)
    assert g.failing_file(tb) == "agent/foo.py"  # en içteki repo dosyası


def test_takilan_surum_oldurulur_ve_los_good_a_doner(tmp_path):
    r = _mini_repo(tmp_path)
    shutil.copy(ROOT / "agent" / "heartbeat.py", r / "agent" / "heartbeat.py")
    _g(r, "add", "-A")
    _g(r, "commit", "-qm", "heartbeat")
    env = {**ENV, "LOS_GUARD_HANG": "2"}
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0
    # takılan sürüm: heartbeat başlatıp sonsuz bekler
    (r / "losmanchos.py").write_text(
        "from agent import heartbeat; heartbeat.install()\n"
        "import time\nwhile True: time.sleep(0.2)\n")
    _g(r, "commit", "-qam", "evrim: takılan")
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=env, capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr
    assert "TAKILDI" in p.stderr
    assert "iyi surum" in (r / "losmanchos.py").read_text()
    assert _g(r, "branch", "--list", "crashed/*").stdout.strip()


def test_idle_beklerken_oldurulmez(tmp_path):
    r = _mini_repo(tmp_path)
    shutil.copy(ROOT / "agent" / "heartbeat.py", r / "agent" / "heartbeat.py")
    (r / "losmanchos.py").write_text(
        "from agent import heartbeat; heartbeat.install()\n"
        "import time\nwith heartbeat.idle():\n    time.sleep(6)\nprint('bitti')\n")
    _g(r, "add", "-A")
    _g(r, "commit", "-qm", "idle")
    env = {**ENV, "LOS_GUARD_HANG": "2"}
    p = subprocess.run([sys.executable, "guard.py"], cwd=r, env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0 and "TAKILDI" not in p.stderr


def test_hbwatch_duvar_saati_sicramasi_sahte_hang_uretmez(tmp_path, monkeypatch):
    """Dosyadaki damga çok eski olsa bile (saat sıçradı) içerik yeni değiştiyse hang sayılmaz."""
    import time as _t
    g = _load_guard(_mini_repo(tmp_path))
    g.HB_FILE = tmp_path / "hb"
    clock = [1000.0]
    monkeypatch.setattr(g.time, "monotonic", lambda: clock[0])
    w = g.HbWatch()
    g.HB_FILE.write_text(f"busy {_t.time() - 9999:.3f}")  # damga 9999 sn eski
    hung, age, _ = w.check(limit=30)
    assert hung is False and age == 0  # içerik yeni görüldü
    clock[0] += 10
    assert w.check(limit=30)[0] is False
    clock[0] += 25  # 35 sn boyunca içerik değişmedi (guard 5 sn'de bir yokluyor)
    assert w.check(limit=30)[0] is False  # yoklama aralığı 25 > 15: guard durmuştu, sayaç sıfırlanır
    for _ in range(7):  # düzenli yoklamayla 35 sn
        clock[0] += 5
        res = w.check(limit=30)
    assert res[0] is True


def test_hbwatch_beat_geldikce_hang_degil(tmp_path, monkeypatch):
    g = _load_guard(_mini_repo(tmp_path))
    g.HB_FILE = tmp_path / "hb"
    clock = [0.0]
    monkeypatch.setattr(g.time, "monotonic", lambda: clock[0])
    w = g.HbWatch()
    for i in range(30):
        g.HB_FILE.write_text(f"busy {i}.0")
        clock[0] += 5
        assert w.check(limit=30)[0] is False


def test_hbwatch_idle_hang_degil(tmp_path, monkeypatch):
    g = _load_guard(_mini_repo(tmp_path))
    g.HB_FILE = tmp_path / "hb"
    clock = [0.0]
    monkeypatch.setattr(g.time, "monotonic", lambda: clock[0])
    w = g.HbWatch()
    g.HB_FILE.write_text("idle 1.0")
    for _ in range(20):
        clock[0] += 5
        assert w.check(limit=30)[0] is False
