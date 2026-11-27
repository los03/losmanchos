# -*- coding: utf-8 -*-
"""Geçmiş oturum/gözlem araması (Hermes 'session search' esinli; LLM özetlemesi yok, deterministik)."""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_SECRET_RX = re.compile(
    r"ghp_[A-Za-z0-9]{20}|github_pat_[A-Za-z0-9_]{20}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
    r"|KGAT_[A-Za-z0-9]{10}|-----BEGIN [A-Z ]*PRIVATE KEY")
_SKIP_KINDS = {"task_begin"}      # görevin kendi yankısı: bilgi değil


def _clean(text: str, limit: int) -> str:
    return _SECRET_RX.sub("[gizli]", str(text or ""))[:limit]


def session_search(query: str, limit: int = 5) -> str:
    """Geçmiş görev/gözlem kayıtlarında ara (önceki oturumlarda ne yapıldı/ne öğrenildi). Önce özet satırları döner,
    ayrıntı için session_recall(ids) kullan. Kullanım: session_search({"query": "nginx kurulum hatası", "limit": 5})"""
    from agent.obsstore import get_store
    try:
        n = max(1, min(int(limit), 15))
    except (TypeError, ValueError):
        n = 5
    q = (query or "").strip()
    if not q:
        return "HATA: query boş"
    hits = [h for h in get_store().search(q, k=n + 5) if h.get("kind") not in _SKIP_KINDS][:n]
    if not hits:
        return f"Geçmişte '{q[:60]}' ile ilgili kayıt bulunamadı."
    lines = [f"[{h['id']}] {h['kind']}" + (f" ({h['target']})" if h.get("target") else "")
             + f": {_clean(h['summary'], 160)}" for h in hits]
    return "\n".join(lines) + "\n(ayrıntı: session_recall({\"ids\": \"" + ",".join(str(h['id']) for h in hits[:3]) + "\"}))"


def session_recall(ids: str) -> str:
    """session_search'ün döndürdüğü id'lerin TAM ayrıntısını getir. Kullanım: session_recall({"ids": "12,15"})"""
    from agent.obsstore import get_store
    raw = [p for p in re.split(r"[,\s]+", str(ids or "")) if p]
    rows = get_store().get(raw)
    if not rows:
        return "Kayıt bulunamadı."
    out = []
    for r in sorted(rows, key=lambda x: x["id"]):
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(r["ts"])) if r.get("ts") else "?"
        out.append(f"#{r['id']} {when} {r['kind']}"
                   + (f" ({r['target']})" if r.get("target") else "")
                   + f"\n{_clean(r['summary'], 300)}\n{_clean(r['detail'], 1500)}")
    return "\n---\n".join(out)
