"""Repo şişmesini ve sızıntıyı önleyen kontroller: git takibinde büyük/ikili/gizli dosya olmasın."""
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MAX_BYTES = 1_000_000  # istisna: bilinen küçük yerel kütüphaneler aşağıda
ALLOWED_BIG = {"librscrypto.so"}
FORBIDDEN_SUFFIX = (".apk", ".jar", ".arsc", ".bak")
FORBIDDEN_NAMES = ("deepseek_token.txt",)


def _tracked():
    r = subprocess.run(["git", "ls-files"], cwd=str(BASE), capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return [p for p in r.stdout.splitlines() if p]


def test_no_forbidden_files_tracked():
    files = _tracked()
    if files is None:
        return  # git yoksa atla
    bad = [p for p in files if p.endswith(FORBIDDEN_SUFFIX) or Path(p).name in FORBIDDEN_NAMES
           or p.startswith("state/")]
    assert not bad, f"takipte olmaması gerekenler: {bad}"


def test_no_big_files_tracked():
    files = _tracked()
    if files is None:
        return
    big = []
    for p in files:
        f = BASE / p
        if f.is_file() and f.stat().st_size > MAX_BYTES and Path(p).name not in ALLOWED_BIG:
            big.append((p, f.stat().st_size))
    assert not big, f"1MB üstü takipli dosyalar: {big}"
