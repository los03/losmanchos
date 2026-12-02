"""Bağımlılık grafiği — dosya değişince ne etkilenir?"""

import re
from pathlib import Path
from typing import List

from config import CONFIG


# Uzantıya göre bağımlılık kuralları
DEP_RULES = {
    ".xml": [r'@string/(\w+)', r'@layout/(\w+)', r'@drawable/(\w+)'],
    ".py": [r'^import\s+(\w+)', r'^from\s+(\w+)'],
    ".sh": [r'source\s+(\S+)', r'\.\s+(\S+)'],
}


def _find_refs(content: str, ext: str) -> List[str]:
    refs = []
    for pat in DEP_RULES.get(ext, []):
        for m in re.finditer(pat, content, re.MULTILINE):
            refs.append(m.group(1))
    return refs


def affected_by(path: str, search_dir: str = None) -> str:
    """Bu dosya değişince hangi dosyalar etkilenir?"""
    p = Path(path) if path.startswith("/") else (CONFIG.work_dir / path)
    if not p.exists():
        return f"❌ Dosya yok: {p}"

    search = Path(search_dir) if search_dir else CONFIG.work_dir
    if not search.exists():
        return f"❌ Dizin yok: {search}"

    # Dosya adı (uzantısız)
    stem = p.stem
    ext = p.suffix

    hits = []
    for f in search.rglob("*"):
        if not f.is_file() or f == p:
            continue
        try:
            content = f.read_text(errors="ignore")
        except Exception:
            continue
        if stem in content:
            hits.append(str(f.relative_to(search)))

    if not hits:
        return f"📊 {p.name} → etkilenen dosya yok"
    return f"📊 {p.name} → {len(hits)} dosya:\n" + "\n".join(f"  • {h}" for h in hits[:10])


def file_refs(path: str) -> str:
    """Bu dosya hangi dosyalara bağlı?"""
    p = Path(path) if path.startswith("/") else (CONFIG.work_dir / path)
    if not p.exists():
        return f"❌ Dosya yok: {p}"
    try:
        content = p.read_text(errors="ignore")
    except Exception as e:
        return f"❌ Okuma: {e}"

    refs = _find_refs(content, p.suffix)
    if not refs:
        return f"📊 {p.name} → bağımlılık yok"
    return f"📊 {p.name} → {len(refs)} bağımlılık:\n" + "\n".join(f"  • {r}" for r in refs[:15])
