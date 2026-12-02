# -*- coding: utf-8 -*-
"""Beyin sayfası için hafif olay günlüğü: state/beyin_events.jsonl (yalnız ad/süre/durum; argüman ve çıktı YOK).
LOS_BEYIN=0 ile kapanır. Hata ASLA çağıranı bozmaz. 1 MB aşılırsa yarıya kırpılır."""
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = 1_000_000


def path():
    return ROOT / "state" / "beyin_events.jsonl"


def log(kind, **kw):
    if os.environ.get("LOS_BEYIN", "1") == "0":
        return
    try:
        p = path()
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists() and p.stat().st_size > MAX_BYTES:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            p.write_text("\n".join(lines[len(lines) // 2:]) + "\n", encoding="utf-8")
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "kind": kind}
        rec.update({k: v for k, v in kw.items() if isinstance(v, (str, int, float, bool)) or v is None})
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def read(limit=40):
    p = path()
    if not p.exists():
        return []
    out = []
    for l in p.read_text(encoding="utf-8", errors="ignore").splitlines()[-limit:]:
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out
