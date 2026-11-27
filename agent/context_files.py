# -*- coding: utf-8 -*-
"""Proje bağlam dosyaları (Hermes 'context files' esinli): .losmanchos.md / AGENTS.md her görevde prompt'a girer.

Güvenlik: depodan gelen metin GÜVENİLMEZ girdidir. HTML yorumları (gizli talimat) ve görünmez
unicode karakterleri atılır; gizli anahtar / talimat-enjeksiyonu / kontrol etiketi varsa dosya
tümden ENGELLENİR (kısmen alınmaz) ve engel nedeni tek satırla bildirilir.
CLAUDE.md bilerek yüklenmez (geliştirici rehberi, büyük)."""
from __future__ import annotations

import re

from config import CONFIG

CANDIDATES = (".losmanchos.md", "AGENTS.md")     # öncelik sırası; İLK bulunan alınır
MAX_CHARS = 1500

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_INVISIBLE = re.compile("[\u200b\u200c\u200d\u200e\u200f\u202a-\u202e\u2060-\u2064\ufeff]")


def sanitize(text: str) -> str:
    t = _HTML_COMMENT.sub("", text or "")
    t = _INVISIBLE.sub("", t)
    return t.strip()


def _truncate(t: str, limit: int = MAX_CHARS) -> str:
    if len(t) <= limit:
        return t
    head = int(limit * 0.7)
    tail = limit - head - 20
    return t[:head] + "\n…(kısaltıldı)…\n" + t[-tail:]


def load() -> tuple[str, str]:
    """(dosya_adı, güvenli_metin). Yoksa ('',''); engellendiyse (ad, '') ve neden için blocked_reason()."""
    for name in CANDIDATES:
        p = CONFIG.base_dir / name
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # tarama ham metne de uygulanır: yorum içine gizlenmiş enjeksiyon da engel sebebidir
        from agent.curated_memory import INJECT_RX, SECRET_RX
        if SECRET_RX.search(raw) or INJECT_RX.search(_INVISIBLE.sub("", raw)):
            return name, ""
        clean = sanitize(raw)
        return name, _truncate(clean) if clean else ""
    return "", ""


def prompt_block() -> str:
    name, text = load()
    if not name:
        return ""
    if not text:
        # bulundu ama boş ya da engellendi
        from agent.curated_memory import INJECT_RX, SECRET_RX
        try:
            raw = (CONFIG.base_dir / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        if SECRET_RX.search(raw) or INJECT_RX.search(_INVISIBLE.sub("", raw)):
            return f"## PROJE BAĞLAMI\n[{name} ENGELLENDİ: gizli anahtar/talimat-enjeksiyonu kalıbı içeriyor; yok sayıldı]"
        return ""
    return f"## PROJE BAĞLAMI ({name})\n{text}"
