# -*- coding: utf-8 -*-
"""Skill araçları: ajan yeteneklerini talep üzerine yükler / yeni yetenek yazar."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def load_skill(name: str) -> str:
    """Bir skill'in TAM talimatını yükle. Kullanım: load_skill({"name": "termux-tema"})"""
    from agent import skillbook
    body = skillbook.load(name)
    return body or f"Skill bulunamadı: {name}. Mevcut: {skillbook.index()[:200]}"


def save_skill(name: str, description: str, body: str, tags: str = "") -> str:
    """Yeni bir skill (yetenek) kaydet — kendini geliştirme. Kullanım:
    save_skill({"name": "x", "description": "...", "body": "adımlar...", "tags": "a,b"})"""
    from agent import skillbook
    ok, msg = skillbook.save(name, description, body, tags)
    return msg


def list_skills() -> str:
    """Mevcut tüm skill'leri (ad + açıklama) listele."""
    from agent import skillbook
    return skillbook.index() or "(skill yok)"
