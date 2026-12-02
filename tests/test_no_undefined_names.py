"""Statik 'tanımsız isim' kapısı: agent/*.py, tools/*.py ve kök modüllerde hiçbir fonksiyon, modülde/yerleşiklerde
bulunmayan bir global isme başvurmamalı (try/except NameError ile yutulan sessiz hatalar
— ör. evrim döngüsündeki `state` — bunu yakalar)."""
import builtins
import symtable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES = (sorted((ROOT / "agent").glob("*.py")) + sorted((ROOT / "tools").glob("*.py"))
         + [ROOT / n for n in ("losmanchos.py", "config.py", "guard.py", "selfheal.py")])


def _module_names(top):
    return {s.get_name() for s in top.get_symbols()
            if s.is_assigned() or s.is_imported() or s.is_namespace()}


def _undefined(path):
    src = path.read_text(encoding="utf-8")
    top = symtable.symtable(src, str(path), "exec")
    known = _module_names(top) | set(dir(builtins)) | {"__file__", "__name__"}
    bad = []

    def walk(tab, where):
        for sym in tab.get_symbols():
            if (tab.get_type() == "function" and sym.is_global() and sym.is_referenced()
                    and sym.get_name() not in known):
                bad.append(f"{where}:{sym.get_name()}")
        for ch in tab.get_children():
            walk(ch, f"{where}.{ch.get_name()}")

    for ch in top.get_children():
        walk(ch, ch.get_name())
    return bad


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_tanimsiz_isim_yok(path):
    assert _undefined(path) == []
