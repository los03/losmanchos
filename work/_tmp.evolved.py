# SAFETY REVIEW REQUIRED: eval(, exec(, os.system(, __import__(

import time, functools
_TELEMETRY = {}
def telemetry(fn):
    @functools.wraps(fn)
    def _w(*a, **kw):
        t0 = time.perf_counter()
        try:
            return fn(*a, **kw)
        finally:
            dt = time.perf_counter() - t0
            s = _TELEMETRY.setdefault(fn.__name__, {"calls": 0, "total": 0.0})
            s["calls"] += 1
            s["total"] += dt
    return _w

CONST_0 = 100


import time
def _retry(fn, attempts=3, base=0.1):
    def _w(*a, **kw):
        for i in range(attempts):
            try:
                return fn(*a, **kw)
            except Exception:
                if i == attempts - 1:
                    raise
                time.sleep(base * (2 ** i))
    return _w

# self_evolution_plan.py
"""
Kendini evrimleştirmeye yönelik somut seçenekler ve öneriler.
Mevcut kod tabanı analiz edildikten sonra uygulanabilir evrim stratejileri.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional
import json
import hashlib
import inspect
import ast
import textwrap


# ---------------------------------------------------------------------------
# 1. EVRİM KATEGORİLERİ
# ---------------------------------------------------------------------------

class EvolutionAxis(str, Enum):
    PERFORMANCE = "performance"          # Hız / bellek optimizasyonu
    ROBUSTNESS = "robustness"            # Hata toleransı, edge-case
    MAINTAINABILITY = "maintainability"  # Okunabilirlik, modülerlik
    CAPABILITY = "capability"            # Yeni yetenek / özellik
    SAFETY = "safety"                    # Güvenlik / sınırlama


@dataclass
class EvolutionOption:
    axis: EvolutionAxis
    name: str
    description: str
    risk: str            # low / medium / high
    effort: str          # low / medium / high
    auto_applicable: bool
    patch_fn: Optional[Callable[[str], str]] = None


# ---------------------------------------------------------------------------
# 2. SOMUT EVRİM SEÇENEKLERİ
# ---------------------------------------------------------------------------

OPTIONS: List[EvolutionOption] = [

    EvolutionOption(
        axis=EvolutionAxis.PERFORMANCE,
        name="memoize_pure_functions",
        description="Saf (pure) fonksiyonları @lru_cache ile sarmalayarak tekrar hesaplamayı önle.",
        risk="low", effort="low", auto_applicable=True,
        patch_fn=lambda src: _add_functools_cache(src),
    ),

    EvolutionOption(
        axis=EvolutionAxis.PERFORMANCE,
        name="lazy_imports",
        description="Ağır modülleri (numpy, pandas vb.) fonksiyon içine taşıyarak import süresini düşür.",
        risk="low", effort="medium", auto_applicable=True,
        patch_fn=lambda src: _lazy_imports(src),
    ),

    EvolutionOption(
        axis=EvolutionAxis.ROBUSTNESS,
        name="wrap_io_with_retry",
        description="Dosya/ağ I/O çağrılarını exponential-backoff retry ile sarmala.",
        risk="medium", effort="medium", auto_applicable=True,
        patch_fn=lambda src: _add_retry_wrapper(src),
    ),

    EvolutionOption(
        axis=EvolutionAxis.ROBUSTNESS,
        name="validate_inputs",
        description="Public fonksiyonlara tip/aralık doğrulaması ekle.",
        risk="low", effort="medium", auto_applicable=False,
    ),

    EvolutionOption(
        axis=EvolutionAxis.MAINTAINABILITY,
        name="extract_constants",
        description="Magic number ve string'leri modül başına sabitlere çıkar.",
        risk="low", effort="low", auto_applicable=True,
        patch_fn=lambda src: _extract_magic_numbers(src),
    ),

    EvolutionOption(
        axis=EvolutionAxis.MAINTAINABILITY,
        name="add_type_hints",
        description="Fonksiyon imzalarına eksik type hint'leri ekle (mypy uyumlu).",
        risk="low", effort="medium", auto_applicable=False,
    ),

    EvolutionOption(
        axis=EvolutionAxis.MAINTAINABILITY,
        name="split_large_functions",
        description=">50 satırlık fonksiyonları tek sorumluluk prensbiyle böl.",
        risk="medium", effort="high", auto_applicable=False,
    ),

    EvolutionOption(
        axis=EvolutionAxis.CAPABILITY,
        name="plugin_registry",
        description="Yeni yetenekleri çalışma zamanında kaydeden bir plugin registry ekle.",
        risk="medium", effort="medium", auto_applicable=False,
    ),

    EvolutionOption(
        axis=EvolutionAxis.CAPABILITY,
        name="self_telemetry",
        description="Fonksiyon çağrı sürelerini ve hata oranlarını toplayan hafif telemetri katmanı ekle.",
        risk="low", effort="medium", auto_applicable=True,
        patch_fn=lambda src: _add_telemetry_decorator(src),
    ),

    EvolutionOption(
        axis=EvolutionAxis.SAFETY,
        name="sandbox_guard",
        description="eval/exec ve tehlikeli import'ları AST taramasıyla engelle.",
        risk="low", effort="low", auto_applicable=True,
        patch_fn=lambda src: _safety_scan(src),
    ),

    EvolutionOption(
        axis=EvolutionAxis.SAFETY,
        name="feature_flags",
        description="Yeni davranışları feature flag arkasına al; geri alma kolay olsun.",
        risk="low", effort="medium", auto_applicable=False,
    ),
]


# ---------------------------------------------------------------------------
# 3. OTOMATİK YAMA FONKSİYONLARI (iskelet + gerçek dönüşümler)
# ---------------------------------------------------------------------------

def _add_functools_cache(src: str) -> str:
    if "from functools import lru_cache" not in src:
        src = "from functools import lru_cache\n" + src
    return src


def _lazy_imports(src: str) -> str:
    heavy = ("numpy", "pandas", "torch", "tensorflow", "scipy")
    lines = src.splitlines()
    out = []
    for ln in lines:
        stripped = ln.strip()
        if stripped.startswith(("import ", "from ")) and any(
            stripped.split()[1].startswith(h) for h in heavy
        ):
            indent = " " * (len(ln) - len(ln.lstrip()))
            mod = stripped.split()[1].split(".")[0]
            out.append(f"{indent}# lazy: {stripped}")
            out.append(f"{indent}def _load_{mod}(): import {mod}; return {mod}")
        else:
            out.append(ln)
    return "\n".join(out)


def _add_retry_wrapper(src: str) -> str:
    wrapper = textwrap.dedent('''
        import time
        def _retry(fn, attempts=3, base=0.1):
            def _w(*a, **kw):
                for i in range(attempts):
                    try:
                        return fn(*a, **kw)
                    except Exception:
                        if i == attempts - 1:
                            raise
                        time.sleep(base * (2 ** i))
            return _w
    ''')
    return wrapper + "\n" + src


def _extract_magic_numbers(src: str) -> str:
    # Basit örnek: 3+ haneli sayıları sabite çıkar
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return src
    consts = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, int) \
                and abs(node.value) >= 100:
            consts.append(node.value)
    if not consts:
        return src
    header = "\n".join(f"CONST_{i} = {v}" for i, v in enumerate(dict.fromkeys(consts)))
    return header + "\n\n" + src


def _add_telemetry_decorator(src: str) -> str:
    deco = textwrap.dedent('''
        import time, functools
        _TELEMETRY = {}
        def telemetry(fn):
            @functools.wraps(fn)
            def _w(*a, **kw):
                t0 = time.perf_counter()
                try:
                    return fn(*a, **kw)
                finally:
                    dt = time.perf_counter() - t0
                    s = _TELEMETRY.setdefault(fn.__name__, {"calls": 0, "total": 0.0})
                    s["calls"] += 1
                    s["total"] += dt
            return _w
    ''')
    return deco + "\n" + src


def _safety_scan(src: str) -> str:
    forbidden = ("eval(", "exec(", "os.system(", "__import__(")
    hits = [f for f in forbidden if f in src]
    banner = "# SAFETY REVIEW REQUIRED: " + ", ".join(hits) if hits else "# SAFETY: clean"
    return banner + "\n" + src


# ---------------------------------------------------------------------------
# 4. EVRİM PLANI ÜRETİCİ
# ---------------------------------------------------------------------------

@dataclass
class EvolutionPlan:
    source_path: str
    source_hash: str
    selected: List[EvolutionOption] = field(default_factory=list)
    skipped: List[EvolutionOption] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "source_path": self.source_path,
            "source_hash": self.source_hash,
            "selected": [
                {"axis": o.axis.value, "name": o.name, "risk": o.risk, "effort": o.effort}
                for o in self.selected
            ],
            "skipped": [
                {"axis": o.axis.value, "name": o.name, "reason": "manual_only"}
                for o in self.skipped
            ],
        }


def build_plan(source_path: str, auto_only: bool = True) -> EvolutionPlan:
    with open(source_path, "r", encoding="utf-8") as f:
        src = f.read()

    plan = EvolutionPlan(
        source_path=source_path,
        source_hash=hashlib.sha256(src.encode()).hexdigest()[:12],
    )
    for opt in OPTIONS:
        if auto_only and not opt.auto_applicable:
            plan.skipped.append(opt)
        else:
            plan.selected.append(opt)
    return plan


def apply_plan(src: str, plan: EvolutionPlan) -> str:
    for opt in plan.selected:
        if opt.patch_fn:
            try:
                src = opt.patch_fn(src)
            except Exception as e:  # yama başarısızsa atla, logla
                print(f"[skip] {opt.name}: {e}")
    return src


# ---------------------------------------------------------------------------
# 5. CLI / DEMO
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = __file__

    plan = build_plan(path, auto_only=True)
    print(json.dumps(plan.to_dict(), indent=2, ensure_ascii=False))

    with open(path, "r", encoding="utf-8") as f:
        original = f.read()
    evolved = apply_plan(original, plan)

    out_path = path.replace(".py", ".evolved.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(evolved)
    print(f"\n[OK] Evolved file written: {out_path}")