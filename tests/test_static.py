"""Statik kapı: repo genelinde tanımsız isim yok + kapı bunu gerçekten yakalıyor."""
import subprocess
from pathlib import Path

from agent.test_runner import undefined_names, full_test

ROOT = Path(__file__).resolve().parent.parent
SKIP = ("download/", "download_denizli/", "scripts/oneoff/", "_pre_evolution_backup/", "state/")
# Çalışma-anı kalıntıları (selfheal/sandbox LLM'in yazdığı deneme kodu) — kod değil
SKIP_NAMES = {"last_try.py", "sh_task.py", "_sandbox.py", "last_try", "_apktool.log"}


def _py_files():
    import os
    out = subprocess.run(["git", "ls-files", "*.py"], cwd=ROOT, capture_output=True, text=True).stdout
    files = [f for f in out.split()
             if not f.startswith(SKIP) and os.path.basename(f) not in SKIP_NAMES]
    return files or [str(p.relative_to(ROOT)) for p in ROOT.glob("agent/*.py")]


def test_repo_genelinde_tanimsiz_isim_yok():
    bad = {}
    for f in _py_files():
        found = undefined_names((ROOT / f).read_text(encoding="utf-8"), f)
        if found:
            bad[f] = found
    assert not bad, bad


def test_silinmis_tanim_yakalanir():
    src = "X = {1}\ndef f():\n    return Y\n"
    assert undefined_names(src) == [(3, "Y")]


def test_muafiyetler():
    assert undefined_names("from m import *\ndef f():\n    return Q\n") == []
    assert undefined_names("def f():\n    try:\n        return s.x\n    except NameError:\n        pass\n") == []
    assert undefined_names("import os.path\nprint(os.sep, __file__, len)\n") == []
    assert undefined_names("def f(a, *b, c=1, **d):\n    return [y for y in a], lambda z: z\n") == []


def test_full_test_kapisi_reddeder(tmp_path):
    p = tmp_path / "bozuk.py"
    p.write_text("def f():\n    return SILINDI\n")
    ok, msg = full_test(p, tmp_path)
    assert not ok and "STATIK" in msg and "SILINDI" in msg


def test_sandbox_yasaklari():
    from agent.executor import run_python_sandbox
    r = run_python_sandbox("import subprocess\n")
    assert r.exit_code == 1 and "Yasak: subprocess" in r.output
