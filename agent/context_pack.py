# -*- coding: utf-8 -*-
"""Görev bağlam paketi (superpowers + claude-mem + graphify esinli).

Evrim değil, GENEL görevler için: skill seç, kod grafı, strateji, geçmiş gözlem.
Token-dostu tek blok; LLM her görevde kör gezmesin.
"""
from __future__ import annotations

# Sessizce yutulan hata sayacı (parça adı -> sayı). Sağlıklı sistemde hep 0; /yetenek ve CI gösterir.
_FAILS = {"awareness": 0, "skill": 0, "graf": 0, "strateji": 0, "gozlem": 0, "bellek": 0, "baglam": 0}


def stats() -> dict:
    return dict(_FAILS)


def reset_stats() -> None:
    for k in _FAILS:
        _FAILS[k] = 0


def for_task(user_message: str, budget_chars: int = 2200) -> str:
    """TASK/method/legacy promptuna eklenecek kısa paket."""
    msg = (user_message or "").strip()
    parts: list[str] = []

    # 0) Yeteneklerim (canlı): ana motor hangi skill/araç/harita olduğunu BİLSİN
    try:
        from agent.capabilities import awareness
        a = awareness()
        if a:
            parts.append(a)
    except Exception:
        _FAILS["awareness"] += 1

    # 1) Superpowers: eşleşen skill'in TAM gövdesi (1 adet, tembel)
    try:
        from agent import skillbook
        names = skillbook.match(msg, k=1)
        for name in names:
            body = skillbook.load(name)
            if body:
                parts.append(f"## AKTİF SKILL: {name}\n{body[:900]}")
                break
    except Exception:
        _FAILS["skill"] += 1

    # 2) Kod grafı (genel — yalnız evrim değil)
    try:
        from agent import codegraph as cg
        g = cg.prompt_context(msg, budget_chars=900)
        if g and "kod grafı yok" not in g:
            parts.append(g)
    except Exception:
        _FAILS["graf"] += 1

    # 3) Strateji belleği (benzer görevde işe yarayan komutlar)
    try:
        from agent.strategy_memory import get_strategy
        s = get_strategy().format_for_prompt(msg)
        if s:
            parts.append(s.strip())
    except Exception:
        _FAILS["strateji"] += 1

    # 4) Gözlem deposu (task observer / claude-mem hafif)
    try:
        from agent.obsstore import get_store
        st = get_store()
        # task_begin = mevcut görevin kendi yankısı (bilgi değil) -> ele
        hits = [h for h in st.search(msg, k=8) if not (isinstance(h, dict) and h.get("kind") == "task_begin")][:4]
        if hits:
            lines = ["## GEÇMİŞ GÖZLEMLER (obsstore)"]
            for h in hits:
                if isinstance(h, dict):
                    lines.append(f"- {h.get('summary') or h}"[:160])
                elif isinstance(h, (list, tuple)) and h:
                    lines.append(f"- {h[1] if len(h) > 1 else h[0]}"[:160])
                else:
                    lines.append(f"- {h}"[:160])
            parts.append("\n".join(lines))
    except Exception:
        _FAILS["gozlem"] += 1

    text = "\n\n".join(parts)
    if len(text) > budget_chars:
        text = text[: budget_chars - 12] + "\n…(kısaltıldı)"

    # Proje bağlam dosyası (.losmanchos.md/AGENTS.md): bütçe dışı, kendi sınırı var
    try:
        from agent import context_files
        cf = context_files.prompt_block()
        if cf:
            text = cf + ("\n\n" + text if text else "")
    except Exception:
        _FAILS["baglam"] += 1

    # Kalıcı bellek + persona: bütçe DIŞI (zaten sınırlı), kısaltılmaz, en başa girer
    try:
        from agent import curated_memory
        mem = curated_memory.prompt_block()
        if mem:
            text = mem + ("\n\n" + text if text else "")
    except Exception:
        _FAILS["bellek"] += 1
    return text


def observe(kind: str, summary: str, detail: str = "", target: str = "") -> None:
    """Görev gözlemi kaydet (başarı/hata/ara adım) — sessiz, best-effort."""
    try:
        from agent.obsstore import get_store
        get_store().record(kind or "task", summary or "", detail or "", target or "")
    except Exception:
        pass
