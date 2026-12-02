"""Canlı Guard LLM onarım doğrulaması (CI/dev). Geçici repo kopyasında kasıtlı hata enjekte eder,
guard.repair'i GERÇEK LLM ile çalıştırır; düzelme + commit + testlerin yeşil kalması şart.
Asıl repoyu değiştirmez. Çıkış 0 = geçti. Kullanım: python scripts/live_guard_check.py"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
REL = "agent/pipguard.py"
GOOD = '_VALID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")'
BAD = '_VALID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"'  # kapanış parantezi eksik


def sh(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="guardlive_")) / "repo"
    shutil.copytree(SRC, tmp, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    p = tmp / REL
    src = p.read_text(encoding="utf-8")
    if GOOD not in src:
        print("HAZIRLIK HATASI: hedef satır bulunamadı"); return 2
    p.write_text(src.replace(GOOD, BAD), encoding="utf-8")
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "enjekte hata"], tmp)
    broken = sh([sys.executable, "-c", "import agent.pipguard"], tmp)
    if broken.returncode == 0:
        print("HAZIRLIK HATASI: enjekte hata derlenmiş"); return 2
    tail = broken.stderr.strip().splitlines()
    head = sh(["git", "rev-parse", "HEAD"], tmp).stdout.strip()
    code = ("import guard,sys;"
            f"ok=guard.repair('SyntaxError live check','{REL}',{tail!r});"
            "print('REPAIR_OK' if ok else 'REPAIR_FAIL');sys.exit(0 if ok else 1)")
    env = dict(os.environ, LOS_GUARD_LLM="1")
    r = subprocess.run([sys.executable, "-c", code], cwd=tmp, env=env, capture_output=True, text=True, timeout=600)
    print((r.stdout + r.stderr)[-1500:])
    fixed = sh([sys.executable, "-c", "import agent.pipguard"], tmp).returncode == 0
    new_head = sh(["git", "rev-parse", "HEAD"], tmp).stdout.strip()
    subjects = sh(["git", "log", "-5", "--format=%s"], tmp).stdout  # handoff_note ayrı commit atabilir
    committed = new_head != head and "guard: otomatik düzeltme" in subjects
    print(f"repair_rc={r.returncode} import_ok={fixed} committed={committed}")
    shutil.rmtree(tmp.parent, ignore_errors=True)
    return 0 if (r.returncode == 0 and fixed and committed) else 1


if __name__ == "__main__":
    sys.exit(main())
