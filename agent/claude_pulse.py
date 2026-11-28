"""Claude'un o an ne yaptığını beyin sayfasına bildirir: boş 'pulse: ...' commit + push (claude/continue).

Kullanım:  python -m agent.claude_pulse "beyin aralik aciliyor"
Beyin sayfası (tools.beyin_graph) bu commit'i 30 sn'lik git fetch ile görür ve ajan:claude düğümünü AKTİF gösterir (12 dk).
Dosya değişmez (--allow-empty); token yalnız http.extraHeader ile gider (GH_TOKEN env ya da state/gh_token), URL'ye/loga yazılmaz.
"""
import base64
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRANCH = "claude/continue"


def _token():
    t = os.environ.get("GH_TOKEN", "").strip()
    if not t:
        f = ROOT / "state" / "gh_token"
        t = f.read_text().strip() if f.exists() else ""
    return t


def pulse(msg, push=True):
    msg = " ".join(str(msg).split())[:70] or "çalışıyor"
    r = subprocess.run(["git", "commit", "--allow-empty", "-q", "-m", "pulse: " + msg], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        return "commit yok: " + (r.stderr or r.stdout).strip()[:120]
    if not push:
        return "commit tamam (push yok)"
    cmd = ["git"]
    t = _token()
    if t:
        cmd += ["-c", "http.extraHeader=Authorization: Basic " + base64.b64encode(("x-access-token:" + t).encode()).decode()]
    r = subprocess.run(cmd + ["push", "-q", "origin", "HEAD:" + BRANCH], cwd=ROOT, capture_output=True, text=True)
    return "push tamam" if r.returncode == 0 else "push hata: " + (r.stderr or "").strip()[:120].replace(t, "***") if t else "push hata"


if __name__ == "__main__":
    print(pulse(" ".join(sys.argv[1:])))
