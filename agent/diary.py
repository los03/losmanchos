# -*- coding: utf-8 -*-
"""Oturum günlüğü (diary) — oturumlar ARASI kalıcı hafıza.

Three'nin diary fikri: oturum kapanırken kısa bir özet kalıcı dosyaya yazılır;
yeni oturum açılırken son birkaç girdi "boot recall" olarak okunur. Böylece
ajan dün ne yaptığını, hangi hedefte ne bulduğunu bir sonraki gün hatırlar.

compaction oturum İÇİ sıkıştırmadır (RAM/oturum); diary oturumlar ARASI kalıcıdır
(state/diary.md — cihaza özel, git'e girmez). summarize_history'yi paylaşır.
"""
import logging
import time
from pathlib import Path

from config import CONFIG

log = logging.getLogger("los.diary")


def _file() -> Path:
    return CONFIG.state_dir / "diary.md"


def append_entry(summary: str):
    """Tarihli bir günlük girdisi ekle (en fazla ~50 girdi tutulur)."""
    summary = (summary or "").strip()
    if not summary:
        return
    try:
        f = _file()
        f.parent.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M")
        block = f"\n## {stamp}\n{summary.strip()}\n"
        prev = f.read_text(encoding="utf-8") if f.exists() else "# LOS Günlüğü\n"
        f.write_text(prev + block, encoding="utf-8")
        _trim(f)
    except Exception as e:
        log.warning("diary yazma: %s", e)


def _trim(f: Path, max_entries: int = 50):
    try:
        text = f.read_text(encoding="utf-8")
        parts = text.split("\n## ")
        if len(parts) > max_entries + 1:
            head = parts[0]
            kept = parts[-max_entries:]
            f.write_text(head + "\n## " + "\n## ".join(kept), encoding="utf-8")
    except Exception:
        pass


def recent(n: int = 3) -> str:
    """Son n günlük girdisini döndür (boot recall)."""
    try:
        text = _file().read_text(encoding="utf-8")
    except Exception:
        return ""
    parts = text.split("\n## ")
    entries = parts[1:] if len(parts) > 1 else []
    if not entries:
        return ""
    last = entries[-n:]
    return "## " + "\n## ".join(last)


def write_session_summary(client, history_text: str) -> str:
    """Oturum kapanırken: geçmişi özetle ve günlüğe yaz. Özeti döndürür."""
    from agent.compaction import summarize_history
    summary = summarize_history(client, history_text)
    if summary and not (summary.lstrip().startswith("{") and '"domain"' in summary):
        append_entry(summary)
        return summary
    return ""


def boot_recall(memory=None) -> str:
    """Açılışta: son günlükleri getir, belleğe düşük-güvenle ekle (hatırlansın)."""
    text = recent(3)
    if not text:
        return ""
    if memory is not None:
        try:
            # Günlüğü hatırlanabilir yap (düşük güven: eski/özet bilgi)
            memory.add_fact("GEÇMİŞ OTURUM: " + text[:600], confidence=0.5)
        except Exception:
            pass
    return text
