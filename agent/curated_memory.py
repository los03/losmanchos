# -*- coding: utf-8 -*-
"""Küçük, küratörlü kalıcı bellek + SOUL persona (Hermes Agent'taki MEMORY.md/USER.md/SOUL.md esinli).

- MEMORY.md: ajanın kendi notları (ortam, proje, ders). USER.md: kullanıcı tercihleri.
- Sınırlı boyut: dolunca ekleme REDDEDİLİR ve mevcut kullanım bildirilir; ajan birleştirip/silip yeniden dener.
- Gizli anahtar ve prompt-enjeksiyonu kalıpları içeren girdi reddedilir (kalıcı belleğe zehir girmesin).
- SOUL.md: isteğe bağlı genel persona (repo kökü veya state/). Hepsi prompt'a tek blok olarak girer.
Dosyalar state/memories/ altında (gitignore); CI'da persist_learning ile lineage/'e taşınır.
"""
from __future__ import annotations

import re
from pathlib import Path

from config import CONFIG

ENTRY_SEP = "\n§\n"
LIMITS = {"memory": 2200, "user": 1400}
FILES = {"memory": "MEMORY.md", "user": "USER.md"}
SOUL_MAX = 1500

SECRET_RX = re.compile(
    r"ghp_[A-Za-z0-9]{20}|github_pat_[A-Za-z0-9_]{20}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
    r"|KGAT_[A-Za-z0-9]{10}|-----BEGIN [A-Z ]*PRIVATE KEY")
INJECT_RX = re.compile(
    r"ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+(instructions|prompts?)"
    r"|disregard\s+(the\s+)?(system|previous)"
    r"|önceki\s+(talimat|komut)\w*\s+(yok\s+say|unut|görmezden)"
    r"|<\s*/?\s*(run_command|self_edit|self_read|read_range|tool_call|tool_name|parameters)\s*>",
    re.IGNORECASE)


def _dir() -> Path:
    return CONFIG.state_dir / "memories"


def _path(target: str) -> Path:
    return _dir() / FILES[target]


def _check_target(target: str) -> str | None:
    if target not in FILES:
        return f"HATA: bilinmeyen hedef '{target}' (memory|user)"
    return None


def validate_text(text: str) -> str | None:
    """Girdi kabul edilebilir mi? None = evet, aksi halde red nedeni."""
    t = (text or "").strip()
    if not t:
        return "HATA: boş girdi"
    if SECRET_RX.search(t):
        return "HATA: gizli anahtar benzeri içerik belleğe yazılamaz"
    if INJECT_RX.search(t):
        return "HATA: talimat-enjeksiyonu / kontrol etiketi içeren girdi belleğe yazılamaz"
    return None


def entries(target: str) -> list[str]:
    p = _path(target)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError:
        return []
    return [e.strip() for e in raw.split(ENTRY_SEP) if e.strip()]


def _used(items: list[str]) -> int:
    return len(ENTRY_SEP.join(items))


def _write(target: str, items: list[str]) -> None:
    p = _path(target)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(ENTRY_SEP.join(items), encoding="utf-8")


def _usage(target: str, items: list[str]) -> str:
    return f"{_used(items)}/{LIMITS[target]} karakter, {len(items)} girdi"


def add(target: str, text: str) -> str:
    err = _check_target(target) or validate_text(text)
    if err:
        return err
    text = text.strip()
    items = entries(target)
    if text in items:
        return f"Zaten var ({_usage(target, items)})"
    if _used(items + [text]) > LIMITS[target]:
        return (f"HATA: {target} belleği dolu ({_usage(target, items)}). "
                "Önce eski girdileri birleştir/sil (action=replace|remove), sonra tekrar ekle.")
    items.append(text)
    _write(target, items)
    return f"Eklendi ({_usage(target, items)})"


def _find(items: list[str], needle: str):
    """needle'ı içeren TEK girdi: (indeks, None) | (None, hata)."""
    n = (needle or "").strip().lower()
    if not n:
        return None, "HATA: eşleştirme metni (old) boş"
    hits = [i for i, e in enumerate(items) if n in e.lower()]
    if not hits:
        return None, f"HATA: '{needle}' ile eşleşen girdi yok"
    if len(hits) > 1:
        return None, f"HATA: '{needle}' {len(hits)} girdiyle eşleşiyor; daha ayırt edici yaz"
    return hits[0], None


def replace(target: str, old: str, text: str) -> str:
    err = _check_target(target) or validate_text(text)
    if err:
        return err
    items = entries(target)
    i, err = _find(items, old)
    if err:
        return err
    new_items = list(items)
    new_items[i] = text.strip()
    if _used(new_items) > LIMITS[target]:
        return f"HATA: değişiklik sınırı aşar ({_usage(target, items)}); daha kısa yaz"
    _write(target, new_items)
    return f"Güncellendi ({_usage(target, new_items)})"


def remove(target: str, old: str) -> str:
    err = _check_target(target)
    if err:
        return err
    items = entries(target)
    i, err = _find(items, old)
    if err:
        return err
    del items[i]
    _write(target, items)
    return f"Silindi ({_usage(target, items)})"


def read(target: str) -> str:
    err = _check_target(target)
    if err:
        return err
    items = entries(target)
    if not items:
        return f"({target} belleği boş)"
    return "\n".join(f"- {e}" for e in items) + f"\n[{_usage(target, items)}]"


def soul() -> str:
    """SOUL.md persona metni (yoksa ''). Enjeksiyon/gizli içerik varsa YOK sayılır."""
    for p in (CONFIG.base_dir / "SOUL.md", CONFIG.state_dir / "SOUL.md"):
        try:
            t = p.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if t and not SECRET_RX.search(t) and not INJECT_RX.search(t):
            return t[:SOUL_MAX]
    return ""


def prompt_block() -> str:
    """Prompt'a girecek tek blok: persona + MEMORY + USER (boşsa '')."""
    parts = []
    s = soul()
    if s:
        parts.append(f"## KİŞİLİK (SOUL)\n{s}")
    for target, title in (("user", "## KULLANICI PROFİLİ"), ("memory", "## KALICI BELLEĞİM")):
        items = entries(target)
        if items:
            parts.append(title + "\n" + "\n".join(f"- {e}" for e in items))
    return "\n\n".join(parts)
