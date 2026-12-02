"""Token/cagri sayaci: hangi degisiklik ne kadar tasarruf sagladi OLC.

DeepSeek WEB akisi resmi `usage` garanti etmez: her zaman karakter bazli tahmin
(~3 karakter = 1 token) tutulur; akista usage/token alani gorulurse gercek deger
ayrica kaydedilir. LOS_METER=0 ile kapatilir. Kayit: state/meter.jsonl (gitignore'da)."""
import json
import os
import time
from typing import Optional

from config import CONFIG

CHARS_PER_TOKEN = 3


def _find_usage(obj, depth=0) -> Optional[int]:
    """Akis olayinda token sayisi iceren alani ara (accumulated_token_usage, usage...)."""
    if depth > 4:
        return None
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if ("token" in kl and "usage" in kl) or kl in ("usage", "total_tokens"):
                if isinstance(v, (int, float)):
                    return int(v)
                if isinstance(v, dict):
                    t = v.get("total_tokens") or v.get("total")
                    if isinstance(t, (int, float)):
                        return int(t)
            r = _find_usage(v, depth + 1)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for it in obj[:20]:
            r = _find_usage(it, depth + 1)
            if r is not None:
                return r
    return None


class Meter:
    def __init__(self):
        self.enabled = os.environ.get("LOS_METER", "1") != "0"
        self.file = CONFIG.state_dir / "meter.jsonl"
        self.task = None
        self.calls = []          # tamamlanan cagrilar (gorev disinda da birikir)
        self.last = ""            # son gorevin ozet satiri (alt cubuk icin)

    # -- cagri duzeyi --
    def start(self, task_type: str, in_chars: int) -> dict:
        return {"type": task_type, "in": in_chars, "out": 0, "real": None, "t0": time.time()}

    def add_out(self, h: dict, n: int) -> None:
        h["out"] += n

    def note_usage(self, h: Optional[dict], event) -> None:
        if h is None:
            return
        v = _find_usage(event)
        if v is not None:
            h["real"] = max(v, h["real"] or 0)

    def finish(self, h: dict) -> None:
        h["secs"] = round(time.time() - h.pop("t0"), 2)
        self.calls.append(h)
        if self.task is not None:
            self.task["calls"].append(h)

    # -- gorev duzeyi --
    def begin_task(self, label: str) -> None:
        self.task = {"label": (label or "")[:80], "calls": [], "t0": time.time()}

    def end_task(self) -> str:
        t, self.task = self.task, None
        if not t or not self.enabled:
            return ""
        s = self.summarize(t["calls"])
        s["label"], s["secs"] = t["label"], round(time.time() - t["t0"], 1)
        s["ts"] = int(time.time())
        try:
            with open(self.file, "a", encoding="utf-8") as f:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")
        except Exception:
            pass
        real = f" | gercek: {s['real_tokens']}" if s["real_tokens"] else ""
        self.last = (f"📊 {s['calls']} LLM cagrisi | ~{s['est_tokens']} token (tahmini){real} "
                     f"| {s['secs']}s")
        return self.last

    @staticmethod
    def summarize(calls: list) -> dict:
        in_c = sum(c["in"] for c in calls)
        out_c = sum(c["out"] for c in calls)
        by = {}
        for c in calls:
            by[c["type"]] = by.get(c["type"], 0) + 1
        real = [c["real"] for c in calls if c.get("real")]
        return {"calls": len(calls), "in_chars": in_c, "out_chars": out_c,
                "est_tokens": (in_c + out_c) // CHARS_PER_TOKEN,
                "real_tokens": sum(real) if real else 0, "by_type": by}


_meter: Optional[Meter] = None


def get_meter() -> Meter:
    global _meter
    if _meter is None:
        _meter = Meter()
    return _meter


def prompt_breakdown(loop) -> dict:
    """Bu tur için bağlam bileşenlerinin kaba karakter boyutu (gerçek API usage yok, tahmin).
    Her bileşen best-effort: biri patlarsa diğerleri yine döner. /tasarruf komutu için."""
    parts = {}
    try:
        parts["sistem (tam)"] = len(loop._system_prompt("full"))
    except Exception:
        pass
    try:
        parts["sistem (yalin/sohbet)"] = len(loop._system_prompt("chat"))
    except Exception:
        pass
    try:
        from agent import skillbook
        parts["arac/skill semasi"] = len(skillbook.index() or "")
    except Exception:
        pass
    try:
        from agent.capabilities import awareness
        parts["yetenek farkindaligi"] = len(awareness() or "")
    except Exception:
        pass
    try:
        parts["gecmis ozeti (context)"] = len(loop.context.summary() or "")
    except Exception:
        pass
    try:
        parts["bellek ozeti (memory)"] = len(loop.memory.summary() or "")
    except Exception:
        pass
    try:
        from agent import context_files
        parts["proje baglam dosyasi"] = len(context_files.prompt_block() or "")
    except Exception:
        pass
    try:
        from agent import curated_memory
        parts["kalici bellek/persona"] = len(curated_memory.prompt_block() or "")
    except Exception:
        pass
    return parts


def aggregate(path=None) -> dict:
    """state/meter.jsonl toplami: onceki/sonraki karsilastirma icin."""
    p = path or get_meter().file
    rows = []
    try:
        for ln in open(p, encoding="utf-8"):
            ln = ln.strip()
            if ln:
                rows.append(json.loads(ln))
    except FileNotFoundError:
        pass
    n = len(rows)
    if not n:
        return {"tasks": 0}
    return {"tasks": n,
            "avg_calls": round(sum(r["calls"] for r in rows) / n, 1),
            "avg_est_tokens": sum(r["est_tokens"] for r in rows) // n,
            "total_est_tokens": sum(r["est_tokens"] for r in rows),
            "avg_secs": round(sum(r.get("secs", 0) for r in rows) / n, 1)}


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        print(json.dumps(aggregate(), ensure_ascii=False, indent=2))
    else:
        print("kullanim: python -m tools.meter summary")
