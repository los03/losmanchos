# -*- coding: utf-8 -*-
"""Tek komutla kısa durum özeti (token tasarrufu): python -m agent.durum

Çıktı ~25 satır: dal/commit/kirli dosya, son commitler, açık pano görevleri,
HANDOFF'un kısa alanları. Ağ kullanmaz; hata verirse sessizce geçer.
"""
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MAX_TASKS = 6
FIELDS = ("Görev", "Durum", "Sonraki ajan girişi")


def _git(*a):
    try:
        r = subprocess.run(["git", *a], cwd=str(BASE), capture_output=True, text=True, timeout=20)
        return r.stdout.strip()
    except Exception:
        return ""


def _short(s, n=110):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def git_lines():
    br = _git("rev-parse", "--abbrev-ref", "HEAD") or "?"
    head = _git("rev-parse", "--short", "HEAD") or "?"
    dirty = len([l for l in _git("status", "--porcelain").splitlines() if l.strip()])
    out = [f"dal: {br} @ {head} | kirli dosya: {dirty}"]
    out += ["  " + _short(l, 100) for l in _git("log", "--oneline", "-5").splitlines()]
    return out


def task_lines():
    try:
        from agent import autopilot
        tasks = autopilot.fold(autopilot.read_events())
    except Exception:
        return ["pano: okunamadı"]
    live = [t for t in tasks.values() if t["status"] in ("open", "claimed")]
    out = [f"pano: {len(live)} açık/sahipli görev"]
    for t in live[:MAX_TASKS]:
        out.append(f"  #{t['id']} [{t['status']}] {_short(t['text'], 90)}")
    if len(live) > MAX_TASKS:
        out.append(f"  … +{len(live) - MAX_TASKS} görev (python -m agent.autopilot status)")
    return out


def handoff_lines():
    f = BASE / "HANDOFF.md"
    if not f.exists():
        return ["handoff: yok"]
    txt = f.read_text(encoding="utf-8")
    m = re.search(r"<!-- OPEN:BEGIN -->(.*?)<!-- OPEN:END -->", txt, re.S)
    block = m.group(1) if m else ""
    out = []
    for k in FIELDS:
        mm = re.search(r"\*\*" + re.escape(k) + r":\*\*\s*(.+)", block)
        if mm:
            out.append(f"{k}: {_short(mm.group(1), 140)}")
    return out or ["handoff: açık oturum yok"]


def build():
    return "\n".join(git_lines() + task_lines() + handoff_lines()
                     + ["ayrıntı: docs/HANDOFF_ARSIV.md, docs/MIMARI.md, CODEMAP (graf: agent.codegraph)"])


def main(argv=None):
    print(build())
    return 0


if __name__ == "__main__":
    sys.exit(main())
