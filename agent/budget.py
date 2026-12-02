"""Gunluk token butcesi: state/meter.jsonl toplamindan TASARRUF/DUR durumu.

LOS_DAILY_TOKENS=0 (varsayilan) -> kapali. >0: gunluk (UTC) limit.
LOS_LEAN_AT=0.8 -> bu oranda tasarruf modu. Kullanim: python -m agent.budget"""
import json
import os
import time

from config import CONFIG


def _limit() -> int:
    try:
        return max(0, int(os.environ.get("LOS_DAILY_TOKENS", "0")))
    except ValueError:
        return 0


def _lean_at() -> float:
    try:
        v = float(os.environ.get("LOS_LEAN_AT", "0.8"))
    except ValueError:
        v = 0.8
    return min(max(v, 0.0), 1.0)


def day_start(now=None) -> int:
    t = int(now if now is not None else time.time())
    return t - t % 86400


def used_today(path=None, now=None) -> int:
    p = path or (CONFIG.state_dir / "meter.jsonl")
    since = day_start(now)
    total = 0
    try:
        with open(p, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    r = json.loads(ln)
                    if int(r.get("ts", 0)) < since:
                        continue
                    total += int(r.get("real_tokens") or r.get("est_tokens") or 0)
                except (ValueError, TypeError, AttributeError):
                    continue
    except FileNotFoundError:
        pass
    return total


def status(path=None, now=None) -> dict:
    lim = _limit()
    used = used_today(path, now)
    if lim <= 0:
        mode = "off"
    elif used >= lim:
        mode = "stop"
    elif used >= lim * _lean_at():
        mode = "lean"
    else:
        mode = "ok"
    pct = round(100 * used / lim, 1) if lim else 0
    return {"limit": lim, "used": used, "pct": pct, "mode": mode}


def lean_active() -> bool:
    return status()["mode"] in ("lean", "stop")


def exhausted() -> bool:
    return status()["mode"] == "stop"


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False))
