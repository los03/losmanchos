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


# --- Mesaj hikâyesi: bir kullanıcı mesajının adım adım yolculuğu (canlı yayın / TikTok görünümü) ---
# Adımlar: mesaj → niyet → yonlendirici → llm → arac → cevap. Her adım "neden" etiketi taşır.
# Gizlilik: varsayılan YALNIZ adım/neden/süre. Mesaj ve cevap önizlemesi yalnız LOS_BEYIN_SHOW=1 ile (canlı gösteri).
STEPS = ("mesaj", "niyet", "yonlendirici", "llm", "arac", "cevap")
_turn = [0]


def _preview(text, n=80):
    return " ".join(str(text or "").split())[:n]


def stage(step, why="", preview=None, **kw):
    """Adım olayı yaz. step STEPS içinden; 'mesaj' yeni bir tur (turn) başlatır. Hata ASLA çağıranı bozmaz."""
    try:
        if step not in STEPS:
            return
        if step == "mesaj":
            _turn[0] += 1
        extra = dict(kw)
        if preview is not None and os.environ.get("LOS_BEYIN_SHOW", "0") == "1":
            extra["preview"] = _preview(preview)
        log("stage", step=step, why=_preview(why, 90), turn=_turn[0], t=round(time.time(), 2), **extra)
    except Exception:  # noqa: BLE001
        pass
