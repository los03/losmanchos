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
