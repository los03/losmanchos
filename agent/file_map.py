"""Buyuk dosyalar icin otomatik harita: fonksiyonlar, siniflar, araliklar."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Optional


def file_map(path: str, max_functions: int = 50) -> str:
    """Bir Python dosyasinin yapisal haritasini dondur.

    Kisa ve oz docstring. LLM tum dosyayi okumak yerine bu haritadan ilgili yeri secer.
    """
    p = Path(path)
    if not p.is_absolute():
        from config import CONFIG
        p = CONFIG.base_dir / path
    if not p.exists():
        return f"dosya yok: {path}"

    src = p.read_text(encoding="utf-8", errors="replace")
    lines = src.splitlines()
    total = len(lines)

    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return f"syntax hatasi: {exc}"

    imports = []
    funcs = []
    classes = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                imports.append("import " + ", ".join(a.name for a in node.names))
            else:
                mod = node.module or ""
                imports.append(f"from {mod} import " + ", ".join(a.name for a in node.names))
        elif isinstance(node, ast.FunctionDef):
            funcs.append((node.name, node.lineno, getattr(node, "end_lineno", node.lineno)))
        elif isinstance(node, ast.ClassDef):
            classes.append((node.name, node.lineno, getattr(node, "end_lineno", node.lineno)))
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    funcs.append((f"{node.name}.{item.name}", item.lineno, getattr(item, "end_lineno", item.lineno)))

    out = [f"# HARITA: {p.name} ({total} satir)"]
    if imports:
        out.append("")
        out.append("## IMPORT'LAR (ilk 20)")
        out.extend("  " + i for i in imports[:20])
    if classes:
        out.append("")
        out.append("## SINIFLAR")
        for name, start, end in sorted(classes, key=lambda x: x[1]):
            out.append(f"  {name}  (satir {start}-{end}, {end - start + 1} satir)")
    if funcs:
        out.append("")
        out.append("## FONKSIYONLAR (satir araliklari)")
        for name, start, end in sorted(funcs, key=lambda x: x[1])[:max_functions]:
            out.append(f"  {name}  (satir {start}-{end}, {end - start + 1} satir)")
        if len(funcs) > max_functions:
            out.append(f"  ... {len(funcs) - max_functions} fonksiyon daha")

    return "\n".join(out)


def find_in_file(path: str, needle: str) -> str:
    """Dosyada bir kelimeyi/deseni ara, eslesen satirlari numaralariyla dondur.

    Args:
        path: Aranacak dosyanin yolu. Mutlak degilse CONFIG.base_dir'e gore cozulur.
        needle: Satirlarda aranacak metin (basit substring eslesmesi).

    Returns:
        Eslesen her satiri "satir_no| icerik" biciminde iceren metin.
        Dosya yoksa "dosya yok: <path>" dondurur. Eslesme yoksa bos string.
    """
    from pathlib import Path
    from config import CONFIG
    p = Path(path)
    if not p.is_absolute():
        p = CONFIG.base_dir / path
    if not p.exists():
        return f"dosya yok: {path}"
    hits = []
    for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if needle in ln:
            hits.append(f"{i:4d}| {ln}")
    if not hits:
        return f"'{needle}' bulunamadi"
    return f"'{needle}' icin {len(hits)} sonuc:\n" + "\n".join(hits[:30])
