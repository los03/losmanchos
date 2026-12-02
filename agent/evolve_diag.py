# -*- coding: utf-8 -*-
"""Evrimin GÖZÜ + HAFIZASI: boşta oto-evrim LLM'ine uydurma fikir yerine KANIT verir.

Neden: eskiden bağlam yalnız CODEMAP.md'nin ilk satırıydı → öneriler genel ve tekrarlıydı, geri alınan fikirler
tekrar denenirdi. Şimdi (LLM çağrısı olmadan, ucuz, deterministik):
  - ders defteri: son turların fikri + sonucu (geri alınan/başarısız fikir tekrarlanmasın)
  - testsiz modüller (büyükten küçüğe)   - çok uzun fonksiyonlar (AST)
Hakem dosyaları listeye GİRMEZ. Her yardımcı hata verirse sessizce boş döner (evrim asla bunun yüzünden düşmez).
"""
import ast
from pathlib import Path

REFEREE = {"guard.py", "selfheal.py", "handoff.py", "self_test.py", "test_runner.py",
           "evolution_gate.py", "self_tools.py"}
SCAN_DIRS = ("agent", "tools")
MAX_CHARS = 900


def _modules(root):
    for d in SCAN_DIRS:
        for p in sorted((Path(root) / d).glob("*.py")):
            if p.name.startswith("_") or p.name in REFEREE:
                continue
            yield d, p


def lessons(rows, limit=6):
    """Ledger satırlarından (eskiden yeniye) FİKİRLİ turları '[sonuç] fikir ×N (neden)' olarak ver; aynı fikir tek satırda
    toplanır (tekrar sayısı görünür), son `limit` tanesi alınır. Fikirsiz satırlar (LLM hatası / 'öneri yok') ders değildir."""
    seen, order = {}, []
    for r in rows or []:
        idea = (r.get("idea") or "").strip()
        if not idea:
            continue
        k = idea[:90]
        if k in seen:
            order.remove(k)
            seen[k]["n"] += 1
        else:
            seen[k] = {"n": 1}
        seen[k].update(a=r.get("action") or "?", m=(r.get("msg") or "")[:50].strip())
        order.append(k)
    return ["[%s] %s%s (%s)" % (seen[k]["a"], k, " ×%d" % seen[k]["n"] if seen[k]["n"] > 1 else "", seen[k]["m"])
            for k in order][-limit:]


def untested(root, limit=5):
    """tests/ içinde adı hiç geçmeyen modüller, büyükten küçüğe: ['agent/x.py (320 sat)', ...]."""
    try:
        blob = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                         for p in (Path(root) / "tests").glob("*.py"))
    except OSError:
        return []
    miss = []
    for d, p in _modules(root):
        if p.stem not in blob:
            try:
                n = len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
            except OSError:
                continue
            miss.append((n, "%s/%s (%d sat)" % (d, p.name, n)))
    return [t for _, t in sorted(miss, reverse=True)[:limit]]


def long_functions(root, min_lines=100, limit=5):
    """AST ile en uzun fonksiyonlar: ['agent/x.py:fn (140 sat)', ...] (min_lines üstü)."""
    found = []
    for d, p in _modules(root):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            continue
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                ln = (n.end_lineno or n.lineno) - n.lineno + 1
                if ln >= min_lines:
                    found.append((ln, "%s/%s:%s (%d sat)" % (d, p.name, n.name, ln)))
    return [t for _, t in sorted(found, reverse=True)[:limit]]


def diagnose(root, rows=None):
    """LLM bağlamı için kısa KANIT metni (<= MAX_CHARS). Hiçbir alt kaynak yoksa ''."""
    parts = []
    try:
        ls = lessons(rows)
        if ls:
            parts.append("SON DENEMELER (tekrarlama): " + "; ".join(ls))
    except Exception:  # noqa: BLE001
        pass
    for label, fn in (("TESTSİZ MODÜLLER", untested), ("UZUN FONKSİYONLAR", long_functions)):
        try:
            v = fn(root)
            if v:
                parts.append(label + ": " + ", ".join(v))
        except Exception:  # noqa: BLE001
            pass
    return " || ".join(parts)[:MAX_CHARS]
