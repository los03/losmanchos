# -*- coding: utf-8 -*-
"""Zamanlanmış görev aracı (agent/cron.py). Ajanın oluşturduğu işler KAPALI başlar, kullanıcı onaylar."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def cron_manage(action: str, spec: str = "", task: str = "", id: str = "") -> str:
    """Zamanlanmış görevleri yönet. action: add|list|remove. spec: 5 alanlı cron ('30 6 * * 1-5'), 'every 2h' veya 'daily 08:30' (UTC, en az 15 dk).
    Eklenen iş KAPALI başlar; kullanıcı 'python -m agent.cron enable ID' diyene kadar koşmaz.
    Kullanım: cron_manage({"action":"add","spec":"daily 06:00","task":"depo test durumunu özetle"})"""
    from agent import cron
    a = (action or "").strip().lower()
    if a == "add":
        return cron.add(spec, task, by="agent")[1]
    if a == "list":
        return cron.describe()
    if a == "remove":
        return cron.remove(id)[1]
    return "HATA: action add|list|remove olmalı"
