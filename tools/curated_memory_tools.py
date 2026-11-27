# -*- coding: utf-8 -*-
"""Küratörlü kalıcı bellek aracı (MEMORY.md / USER.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def memory_manage(action: str, target: str = "memory", text: str = "", old: str = "") -> str:
    """Kalıcı belleği yönet. action: add|replace|remove|read; target: memory (kendi notların) | user (kullanıcı tercihleri).
    Yalnız kalıcı, gelecekte işe yarayacak bilgiyi yaz (tercih, ortam, ders); anlık görev durumunu YAZMA.
    Kullanım: memory_manage({"action":"add","target":"user","text":"Türkçe, kısa yanıt sever"})"""
    from agent import curated_memory as cm
    a = (action or "").strip().lower()
    if a == "add":
        return cm.add(target, text)
    if a == "replace":
        return cm.replace(target, old, text)
    if a == "remove":
        return cm.remove(target, old)
    if a == "read":
        return cm.read(target)
    return "HATA: action add|replace|remove|read olmalı"
