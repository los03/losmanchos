"""Hakem kapisi: yerel model bir AMAC icin DeepSeek'e yetisti mi? Yetistiyse rotayi ona cevir, dusunce geri al.

Olcum: tools.distill'in ayrilmis DEGERLENDIRME setinde (egitime girmeyen, 'good' etiketli cagrilar) yerel modele
ayni prompt verilir; cevabi ogretmenin (DeepSeek) kabul edilmis cevabiyla amaca ozel metrikle kiyaslanir.

Guvenlik (otomatik terfi icin):
- Yalnizca PROMOTABLE'daki amaclar otomatik terfi eder (kisa, kesin olculebilen isler). Digerleri asla.
- En az MIN_N ornek, hata orani <= MAX_ERR, ortalama skor >= terfi esigi.
- Histerezis: terfi icin yuksek, geri dusme icin DAHA DUSUK esik (rota sik sik oynamasin).
- Yetersiz veri => degisiklik yok. Yerel sunucu kapaliysa hicbir sey degismez.

NOT: Bu dosya terfi kararini verir. Evrimlesen ajanin kendini terfi ettirmemesi icin CONFIG.judge_files
listesine eklenmesi onerilir (liste agent tarafindan degistirilemez; sahibi ekler).

CLI:  python -m agent.route_gate status                    (veri hazir mi? sunucu gerekmez)
      python -m agent.route_gate eval [--apply] [--limit N]
"""
import json
import re
import sys
from typing import Callable, Dict, Optional

MIN_N = 30
MAX_ERR = 0.10
# amac -> terfi esigi (ortalama skor). Esik altina (esik - HYST) dusunce geri alinir.
PROMOTABLE: Dict[str, float] = {"intent": 0.95, "plan_steps": 0.80, "command": 0.85}
HYST = 0.05

_CATEGORIES = ("APPLY_PREVIOUS", "UI_COMMAND", "EVOLUTION", "BUG_BOUNTY", "TASK", "CHAT")


# ---- metrikler: (yerel_cevap, referans_cevap) -> 0..1 ----
def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "").strip().lower())


def _tokens(t: str):
    return re.findall(r"\w+", _norm(t))


def token_f1(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 1.0 if ta == tb else 0.0
    from collections import Counter
    common = sum((Counter(ta) & Counter(tb)).values())
    if common == 0:
        return 0.0
    p, r = common / len(ta), common / len(tb)
    return 2 * p * r / (p + r)


def _category(text: str) -> Optional[str]:
    m = re.search(r'"category"\s*:\s*"([A-Za-z_]+)"', text or "")
    if m:
        return m.group(1).upper()
    up = (text or "").upper()
    for c in _CATEGORIES:
        if c in up:
            return c
    return None


def intent_score(local: str, ref: str) -> float:
    a, b = _category(local), _category(ref)
    return 1.0 if a and a == b else 0.0


def _bash(text: str) -> str:
    m = re.search(r"```(?:bash|sh)?\s*\n(.*?)```", text or "", re.S)
    return (m.group(1) if m else text or "").strip()


def command_score(local: str, ref: str) -> float:
    a, b = _bash(local), _bash(ref)
    if _norm(a) == _norm(b):
        return 1.0
    return min(0.9, token_f1(a, b))     # birebir esit degilse en fazla 0.9: komut hassastir


METRICS: Dict[str, Callable[[str, str], float]] = {
    "intent": intent_score,
    "command": command_score,
}


def metric_for(purpose: str) -> Callable[[str, str], float]:
    return METRICS.get(purpose, token_f1)


# ---- olcum ----
def evaluate(local, calls: list, purpose: str, limit: Optional[int] = None) -> dict:
    """Yerel modeli degerlendirme cagrilarinda kos. {"n","errors","mean","err_rate"}."""
    metric = metric_for(purpose)
    scores, errors = [], 0
    for c in (calls[:limit] if limit else calls):
        try:
            out = "".join(local.complete(c["prompt"], system_prompt=c.get("system", ""),
                                         task_type=c.get("task", "chat")))
            scores.append(metric(out, c["response"]) if out.strip() else 0.0)
            if not out.strip():
                errors += 1
        except Exception:
            errors += 1
            scores.append(0.0)
    n = len(scores)
    return {"n": n, "errors": errors, "err_rate": (errors / n) if n else 0.0,
            "mean": (sum(scores) / n) if n else 0.0}


def decide(purpose: str, current: str, res: dict) -> Optional[str]:
    """'local' | 'deepseek' | None (degisiklik yok)."""
    thr = PROMOTABLE.get(purpose)
    if thr is None or res["n"] < MIN_N:
        return None
    good = res["err_rate"] <= MAX_ERR
    if current != "local":
        return "local" if good and res["mean"] >= thr else None
    if not good or res["mean"] < thr - HYST:
        return "deepseek"
    return None


def update_routes(local, traces_path=None, routes_path=None, apply: bool = False,
                  limit: Optional[int] = None) -> list:
    """Her terfi edilebilir amac icin olc + karar ver. apply=True ise rota dosyasini yazar.
    Rapor: [{"purpose","n","mean","err_rate","from","to"}]"""
    from agent import router
    from tools import distill
    routes = router.load_routes(routes_path)
    report, changed = [], False
    for purpose in PROMOTABLE:
        calls = distill.eval_calls(traces_path, purpose=purpose)
        if not calls:
            continue
        res = evaluate(local, calls, purpose, limit)
        cur = routes.get(purpose, "deepseek")
        new = decide(purpose, cur, res)
        report.append({"purpose": purpose, "n": res["n"], "mean": round(res["mean"], 3),
                       "err_rate": round(res["err_rate"], 3), "from": cur, "to": new or cur})
        if new and new != cur:
            routes[purpose] = new
            changed = True
    if apply and changed:
        router.save_routes(routes, routes_path)
    return report


def readiness(traces_path=None, routes_path=None) -> dict:
    """Egitime/degerlendirmeye hazirlik: terfi edilebilir amac basina eval ornek sayisi, toplam egitim ornegi."""
    import tempfile
    import os
    from agent import router
    from tools import distill
    routes = router.load_routes(routes_path)
    per = {}
    for purpose in PROMOTABLE:
        n = len(distill.eval_calls(traces_path, purpose=purpose))
        per[purpose] = {"eval_good": n, "need": MIN_N, "ready": n >= MIN_N,
                        "route": routes.get(purpose, "deepseek")}
    fd, tmp = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    try:
        train = distill.export_sft(tmp, traces_path)
    finally:
        os.unlink(tmp)
    return {"train_examples": train, "train_need": 200, "train_ready": train >= 200, "purposes": per}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["status"]:
        print(json.dumps(readiness(), ensure_ascii=False, indent=2))
        sys.exit(0)
    if a[:1] != ["eval"]:
        print("kullanim: python -m agent.route_gate status | eval [--apply] [--limit N]")
        sys.exit(2)
    from agent.local_client import LocalClient
    lc = LocalClient()
    if not lc.healthy():
        print("yerel model sunucusu kapali (LOS_LOCAL_URL); degisiklik yapilmadi")
        sys.exit(1)
    lim = int(a[a.index("--limit") + 1]) if "--limit" in a else None
    rep = update_routes(lc, apply="--apply" in a, limit=lim)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if rep else "degerlendirme verisi yok")
