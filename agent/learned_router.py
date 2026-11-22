# -*- coding: utf-8 -*-
"""Öğrenme-katmanı-önce yönlendirme: LLM'i olabildiğince AZ kullan.

Vizyon: "günün sonunda kendi öğrenme katmanımız LLM'in yerini alsın." Bir görev
geldiğinde ÖNCE öğrenilmiş stratejilere bak; görev geçmişte çözülene ÇOK benziyorsa
(yüksek eşik), o işe yarayan komutları LLM'e hiç sormadan DOĞRUDAN çalıştır.
Komutlar yine executor'dan (güvenlik zemini) geçer. Zayıf eşleşmede None döner →
normal LLM yolu. Böylece tekrar eden işlerde LLM kullanımı zamanla azalır.

Sadece stdlib + strategy_memory.
"""
import re

_STOP = {"için", "bir", "ile", "olan", "yap", "ve", "bu", "şu", "da", "de",
         "the", "a", "to", "of", "http", "https", "www"}


def _words(s: str) -> set:
    return {w for w in re.findall(r"[a-zA-Z0-9ğüşıöçĞÜŞİÖÇ.]{3,}", (s or "").lower())
            if w not in _STOP}


def match_score(task: str, past_task: str) -> float:
    """Görev ne kadar benziyor? (ortak kelime / görev kelimeleri oranı, 0-1)."""
    tw, pw = _words(task), _words(past_task)
    if not tw or not pw:
        return 0.0
    return len(tw & pw) / len(tw)


def find_learned_solution(task: str, min_score: float = 0.7):
    """Görev yüksek güvenle (>=min_score) geçmiş bir stratejiyle eşleşiyorsa
    {commands, past_task, score, uses} döndür; yoksa None (→ LLM yoluna git)."""
    try:
        from agent.strategy_memory import get_strategy
        strategies = get_strategy().data.get("strategies", [])
    except Exception:
        return None
    best, best_score = None, 0.0
    for s in strategies:
        cmds = s.get("commands") or []
        if not cmds:
            continue
        sc = match_score(task, s.get("task", ""))
        if sc > best_score:
            best, best_score = s, sc
    if best and best_score >= min_score:
        return {"commands": best.get("commands", [])[:6],
                "past_task": best.get("task", ""),
                "score": round(best_score, 2),
                "uses": best.get("uses", 1)}
    return None
