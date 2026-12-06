# -*- coding: utf-8 -*-
"""Tek komutla kısa durum özeti (token tasarrufu): python -m agent.durum
Kapalı HANDOFF satırlarını arşive taşı: python -m agent.durum arsivle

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
    if not out:                              # serbest biçim: tarihli '- [tarih] [~] ...' satirlari
        for ln in (txt or "").splitlines():
            mm = re.match(r"^- \[[\d-]+\] \[~\]\s*(.+)", ln)
            if mm:
                out.append("açık [~]: " + _short(mm.group(1), 110))
    return out or ["handoff: açık oturum yok"]


_CLOSED = re.compile(r"^- \[[\d-]+\] \[x\]")


def arsivle(handoff=None, arsiv=None):
    """HANDOFF.md'deki kapali [x] satirlari docs/HANDOFF_ARSIV.md sonuna tasir; sayiyi dondurur.
    Oturum basi okuma maliyeti dussun diye: HANDOFF yalniz acik [~] isleri tutar."""
    import datetime
    f = Path(handoff) if handoff else BASE / "HANDOFF.md"
    a = Path(arsiv) if arsiv else BASE / "docs" / "HANDOFF_ARSIV.md"
    lines = f.read_text(encoding="utf-8").splitlines(keepends=True)
    kapali = [ln for ln in lines if _CLOSED.match(ln)]
    if not kapali:
        return 0
    kalan = [ln for ln in lines if not _CLOSED.match(ln)]
    old = a.read_text(encoding="utf-8") if a.exists() else ""
    if old and not old.endswith("\n"):
        old += "\n"
    stamp = datetime.date.today().isoformat()
    a.write_text(old + f"\n## Arşivlendi {stamp}\n" + "".join(
        ln if ln.endswith("\n") else ln + "\n" for ln in kapali), encoding="utf-8")
    f.write_text("".join(kalan), encoding="utf-8")
    return len(kapali)


def cap_lines():
    """Yetenek benchmark'ı (eval.jsonl) özeti: ajan gerçekten daha mı iyi? (eval.yml Actions'ta koşar)."""
    try:
        from agent import evalset
        s = evalset.summary()
    except Exception:
        return []
    if not s.get("var"):
        return ["yetenek: kayıt yok (python -m agent.evalset run · Actions: eval.yml)"]
    line = f"yetenek: {s['passed']}/{s['total']} ({s['score']}) {s['arrow']} nesil {s['gen']} · {s['n']} kayıt"
    reg = s.get("regressions") or []
    if reg:   # önce geçen yetenek şimdi başarısız — toplam skor denetimi kaçırır
        line += f"  ⚠ REGRESYON: {', '.join(reg[:4])}" + (f" +{len(reg)-4}" if len(reg) > 4 else "")
    gap = s.get("overfit_gap") or 0
    if s.get("held_total") and gap >= 0.25:   # görünür≫saklı: aşırı-uydurma şüphesi
        line += f"  ⚠ AŞIRI-UYDURMA (görünür−saklı={gap}, saklı skor {s.get('held_score')})"
    return [line]


def build():
    return "\n".join(git_lines() + task_lines() + handoff_lines() + cap_lines()
                     + ["ayrıntı: docs/HANDOFF_ARSIV.md, docs/MIMARI.md, CODEMAP (graf: agent.codegraph)"])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "arsivle":
        print(f"arşivlendi: {arsivle()} kapalı satır -> docs/HANDOFF_ARSIV.md")
        return 0
    print(build())
    return 0


if __name__ == "__main__":
    sys.exit(main())
