# -*- coding: utf-8 -*-
"""Görev bağlam paketi (superpowers + claude-mem + graphify esinli).

Evrim değil, GENEL görevler için: skill seç, kod grafı, strateji, geçmiş gözlem.
Token-dostu tek blok; LLM her görevde kör gezmesin.
"""
from __future__ import annotations


def for_task(user_message: str, budget_chars: int = 2200) -> str:
    """TASK/method/legacy promptuna eklenecek kısa paket."""
    msg = (user_message or "").strip()
    parts: list[str] = []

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
        pass

    # 2) Kod grafı (genel — yalnız evrim değil)
    try:
        from agent import codegraph as cg
        g = cg.prompt_context(msg, budget_chars=900)
        if g and "kod grafı yok" not in g:
            parts.append(g)
    except Exception:
        pass

    # 3) Strateji belleği (benzer görevde işe yarayan komutlar)
    try:
        from agent.strategy_memory import get_strategy
        s = get_strategy().format_for_prompt(msg)
        if s:
            parts.append(s.strip())
    except Exception:
        pass

    # 4) Gözlem deposu (task observer / claude-mem hafif)
    try:
        from agent.obsstore import get_store
        st = get_store()
        hits = st.search(msg, k=4)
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
        pass

    if not parts:
        return ""
    text = "\n\n".join(parts)
    if len(text) > budget_chars:
        text = text[: budget_chars - 12] + "\n…(kısaltıldı)"
    return text


def observe(kind: str, summary: str, detail: str = "", target: str = "") -> None:
    """Görev gözlemi kaydet (başarı/hata/ara adım) — sessiz, best-effort."""
    try:
        from agent.obsstore import get_store
        get_store().record(kind or "task", summary or "", detail or "", target or "")
    except Exception:
        pass
