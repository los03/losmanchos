# -*- coding: utf-8 -*-
"""Edinilen özellik (yatay gen) araçları."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def list_ext_features() -> str:
    """Başka projelerden edinilen (transplant) özellikleri listele."""
    from agent.ext_loader import list_ext
    d = list_ext()
    if not d:
        return "(henüz edinilen özellik yok)"
    return "\n".join(f"- {m}: {', '.join(fs) or '(fonksiyon yok)'}" for m, fs in d.items())


def use_ext(module: str, func: str, args: str = "") -> str:
    """Edinilen (yatay gen) bir özelliği çağır. args: JSON kwargs.
    Kullanım: use_ext({"module": "kripto", "func": "sifrele", "args": "{\"s\": \"abc\"}"})"""
    import json
    from agent.ext_loader import call_ext
    kw = {}
    if args:
        try:
            kw = json.loads(args) if isinstance(args, str) else dict(args)
        except Exception:
            return f"args JSON değil: {args[:80]}"
    return str(call_ext(module, func, **kw))
