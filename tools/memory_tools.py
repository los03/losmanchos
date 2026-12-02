# -*- coding: utf-8 -*-
"""Aranabilir hafıza araçları (kademeli erişim: önce ara, sonra detay çek)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def search_memory(query: str, k: int = 8) -> str:
    """Geçmiş gözlem/bulguları ara (id + kısa özet döner). Detay için get_memory kullan.
    Kullanım: search_memory({"query": "testphp sqli"})"""
    from agent.obsstore import get_store
    hits = get_store().search(query, k)
    if not hits:
        return "(ilgili kayıt yok)"
    return "\n".join(f"[{h['id']}] ({h['kind']}|{h['target']}) {h['summary']}" for h in hits)


def get_memory(ids: str) -> str:
    """Seçilen gözlem id'lerinin TAM detayını getir. Kullanım: get_memory({"ids": "3,7"})"""
    from agent.obsstore import get_store
    id_list = [x.strip() for x in str(ids).replace(",", " ").split() if x.strip()]
    rows = get_store().get(id_list)
    if not rows:
        return "(kayıt bulunamadı)"
    return "\n\n".join(f"[{r['id']}] {r['kind']} | {r['target']}\n{r['summary']}\n{r['detail']}" for r in rows)
