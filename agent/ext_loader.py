# -*- coding: utf-8 -*-
"""Edinilen özellikler (feature_transplant → agent/ext_*.py) keşif + çağrı.

Yatay gen aktarımı ext_<ad>.py üretir ama bir şey onları kullanmazsa ölü kalır.
Bu yükleyici: ext modüllerini listeler (keşif) ve fonksiyonlarını çağırır.
Çağrı importla olur; modüller zaten transplant'ın statik taraması+karantinasından
geçmiştir (yasak import/çağrı yok). Sadece stdlib."""
import importlib
import inspect
import re
from pathlib import Path

from config import CONFIG


def _ext_dir() -> Path:
    return CONFIG.base_dir / "agent"


def list_ext() -> dict:
    """{'ext_ad': ['fonksiyon1', ...]} — edinilen özellikler ve çağrılabilir fonksiyonları."""
    out = {}
    for p in sorted(_ext_dir().glob("ext_*.py")):
        if p.stem == "ext_loader":
            continue
        name = p.stem
        try:
            src = p.read_text(encoding="utf-8")
            funcs = re.findall(r"^def ([a-zA-Z]\w*)\s*\(", src, re.M)
            out[name] = [f for f in funcs if not f.startswith("_")]
        except Exception:
            out[name] = []
    return out


def call_ext(module: str, func: str, **kwargs):
    """Edinilen bir özelliğin fonksiyonunu çağır. module: 'ext_ad' (ext_ öneki opsiyonel)."""
    module = re.sub(r"[^\w]", "", module or "")
    if not module.startswith("ext_"):
        module = "ext_" + module
    if not (_ext_dir() / f"{module}.py").exists():
        return f"Edinilen özellik yok: {module}"
    try:
        import importlib.util as _u
        _spec = _u.spec_from_file_location(module, _ext_dir() / f"{module}.py")
        mod = _u.module_from_spec(_spec)
        _spec.loader.exec_module(mod)
        fn = getattr(mod, func, None)
        if not fn or not inspect.isfunction(fn):
            return f"Fonksiyon yok: {module}.{func}"
        return fn(**kwargs)
    except Exception as e:
        return f"Hata ({module}.{func}): {e}"


def count() -> int:
    return len(list_ext())
