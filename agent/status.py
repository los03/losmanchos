# -*- coding: utf-8 -*-
"""Durum panosu: ajanın ne öğrendiği, bulduğu, yaşadığı — tek bakışta.

/durum komutu bunu çağırır. Sadece okur, değiştirmez; eksik parçayı sessizce atlar.
"""
import time
from pathlib import Path

from config import CONFIG


def _skills():
    try:
        from agent import skillbook
        sk = skillbook._skills()
        auto = sum(1 for m in sk if m.get("name", "").startswith("oto-"))
        return len(sk), auto, [m["name"] for m in sk]
    except Exception:
        return 0, 0, []


def _memory():
    try:
        from agent import memory as mem_mod
        m = mem_mod.Memory()
        sem = m.data.get("semantic", [])
        lessons = sum(1 for f in sem if f.get("validated"))
        errs = len(m.data.get("errors", []))
        return len(sem), lessons, errs
    except Exception:
        return 0, 0, 0


def _obs():
    try:
        from agent.obsstore import get_store
        return get_store().count()
    except Exception:
        return 0


def _strategy():
    try:
        from agent.strategy_memory import get_strategy
        return len(get_strategy().data.get("strategies", []))
    except Exception:
        return 0


def _crashes():
    try:
        d = CONFIG.state_dir / "crash"
        files = sorted(d.glob("*.txt")) if d.exists() else []
        return len(files), (files[-1].name if files else "")
    except Exception:
        return 0, ""


def _diary_last():
    try:
        from agent import diary
        r = diary.recent(1)
        return r.split("\n", 1)[1][:120] if "\n" in r else r[:120]
    except Exception:
        return ""


def _open_work():
    try:
        from agent.handoff import status_text
        t = status_text() or ""
        return t[:200]
    except Exception:
        return ""


def build_status() -> str:
    sk_n, sk_auto, sk_names = _skills()
    sem, lessons, errs = _memory()
    obs = _obs()
    strat = _strategy()
    cr_n, cr_last = _crashes()
    diary_last = _diary_last()
    lines = ["## 📊 LOS DURUM", ""]
    try:
        from agent import evolution_engine as _ee
        lines.append(_ee.summary())
    except Exception:
        pass
    try:
        from agent import learned_router as _lr
        _ls = _lr.stats_summary()
        if _ls:
            lines.append(_ls)
    except Exception:
        pass
    try:
        from agent import ext_loader as _ext
        _en = _ext.count()
        if _en:
            lines.append(f"🧬 Edinilen özellik (yatay gen): {_en}")
    except Exception:
        pass
    lines.append(f"🧩 Skill: {sk_n} ({sk_auto} otomatik öğrenilen)")
    if sk_names:
        lines.append("   " + ", ".join(sk_names[:10]))
    lines.append(f"🧠 Hafıza: {sem} not ({lessons} doğrulanmış ders), {errs} bilinen hata çözümü")
    lines.append(f"🔎 Gözlem deposu: {obs} kayıt (search_memory ile aranır)")
    lines.append(f"📚 Strateji: {strat} öğrenilmiş yöntem")
    try:
        from agent import context_pack as _cp
        _f = {k: v for k, v in _cp.stats().items() if v}
        lines.append("🗺 Kod grafı: " + ("hazır (CODEMAP.md)" if (CONFIG.base_dir / "CODEMAP.md").exists() else "yok")
                     + (f" · ⚠ sessiz hata: {_f}" if _f else ""))
    except Exception:
        pass
    lines.append(f"💥 Çökme kaydı: {cr_n}" + (f" (son: {cr_last})" if cr_last else ""))
    if diary_last:
        lines.append(f"📔 Son oturum: {diary_last}")
    ow = _open_work()
    if ow and "yok" not in ow.lower():
        lines.append(f"📋 Açık iş: {ow}")
    return "\n".join(lines)
