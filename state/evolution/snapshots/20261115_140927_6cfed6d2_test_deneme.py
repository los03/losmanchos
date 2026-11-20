#!/usr/bin/env python3
"""
tools/test_deneme.py — Losmanchos deneme/duman testi.

Bu dosya, Losmanchos ajaninin temel bilesenlerinin import edilebildigini
ve saglikli sekilde baslatilabildigini dogrulayan basit bir duman testidir.

Kullanim:
    python -m tools.test_deneme
    python tools/test_deneme.py
"""

import os
import sys
import traceback
from dataclasses import dataclass, field
from typing import List, Optional


# ---------------------------------------------------------------------------
# sys.path kurulumu — kok dizini __file__ uzerinden hesapla (kalici cozum)
# ---------------------------------------------------------------------------
def _root_dir() -> str:
    """Proje kok dizinini bu dosyanin konumundan turetir."""
    here = os.path.abspath(os.path.dirname(__file__))
    # tools/ -> kok
    root = os.path.abspath(os.path.join(here, os.pardir))
    return root


def _ensure_path() -> str:
    """Kok dizini sys.path'in basina ekler (tekrarsiz)."""
    root = _root_dir()
    if root not in sys.path:
        sys.path.insert(0, root)
    return root


# ---------------------------------------------------------------------------
# Test altyapisi
# ---------------------------------------------------------------------------
@dataclass
class TestResult:
    name: str
    ok: bool
    detail: str = ""
    exc: Optional[str] = None


@dataclass
class TestSuite:
    results: List[TestResult] = field(default_factory=list)

    def record(self, name: str, ok: bool, detail: str = "", exc: Optional[str] = None) -> None:
        self.results.append(TestResult(name=name, ok=ok, detail=detail, exc=exc))
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
        if exc:
            for line in exc.strip().splitlines():
                print(f"        {line}")

    def passed(self) -> int:
        return sum(1 for r in self.results if r.ok)

    def failed(self) -> int:
        return sum(1 for r in self.results if not r.ok)

    def summary(self) -> bool:
        total = len(self.results)
        print("\n" + "=" * 60)
        print(f"TOPLAM: {total} | GECEN: {self.passed()} | BASARISIZ: {self.failed()}")
        print("=" * 60)
        return self.failed() == 0


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------
def _try_import(module_name: str) -> tuple:
    """Bir modulu import etmeyi dener; (ok, modul_veya_hata_mesaji) doner."""
    try:
        mod = __import__(module_name, fromlist=["*"])
        return True, mod
    except Exception:
        return False, traceback.format_exc()


def _require(module_name: str) -> object:
    """Import basarisizsa ImportError firlatir, aksi halde modulu doner."""
    ok, mod = _try_import(module_name)
    if not ok:
        raise ImportError(f"{module_name} import edilemedi:\n{mod}")
    return mod


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------
def test_imports(suite: TestSuite) -> None:
    """Cekirdek modullerin import edilebilirligini dogrular."""
    core_modules = [
        "config",
        "agent",
        "agent.parser",
        "agent.memory",
        "agent.self_model",
        "ui.render",
    ]
    for name in core_modules:
        ok, mod = _try_import(name)
        if ok:
            suite.record(f"import:{name}", True, "ok")
        else:
            suite.record(f"import:{name}", False, "import hatasi", exc=mod)


def test_config(suite: TestSuite) -> None:
    """config.Config sinifinin temel ozelliklerini kontrol eder."""
    try:
        config_mod = _require("config")
        if not hasattr(config_mod, "Config"):
            suite.record("config.Config", False, "Config sinifi yok")
            return
        Config = getattr(config_mod, "Config")
        # get_token metodunun varligini kontrol et
        if hasattr(Config, "get_token"):
            suite.record("config.Config.get_token", True, "mevcut")
        else:
            suite.record("config.Config.get_token", False, "metot yok")
    except Exception:
        suite.record("config.Config", False, "istisna", exc=traceback.format_exc())


def test_parser(suite: TestSuite) -> None:
    """agent.parser.classify fonksiyonunu basit bir girdi ile calistirir."""
    try:
        parser = _require("agent.parser")
        if not hasattr(parser, "classify"):
            suite.record("agent.parser.classify", False, "fonksiyon yok")
            return
        result = parser.classify("merhaba, bu bir deneme mesajidir")
        suite.record("agent.parser.classify", True, f"dondu: {type(result).__name__}")
    except Exception:
        suite.record("agent.parser.classify", False, "istisna", exc=traceback.format_exc())


def test_self_model(suite: TestSuite) -> None:
    """agent.self_model modulunun temel API'sini kontrol eder."""
    try:
        sm = _require("agent.self_model")
        if not hasattr(sm, "get_self_model"):
            suite.record("agent.self_model.get_self_model", False, "fonksiyon yok")
            return
        suite.record("agent.self_model.get_self_model", True, "mevcut")
    except Exception:
        suite.record("agent.self_model", False, "istisna", exc=traceback.format_exc())


def test_render(suite: TestSuite) -> None:
    """ui.render modulunun temel fonksiyonlarini kontrol eder."""
    try:
        render = _require("ui.render")
        required = ["success", "error", "warn"]
        missing = [fn for fn in required if not hasattr(render, fn)]
        if missing:
            suite.record("ui.render", False, f"eksik: {missing}")
        else:
            suite.record("ui.render", True, "temel fonksiyonlar mevcut")
    except Exception:
        suite.record("ui.render", False, "istisna", exc=traceback.format_exc())


def test_memory(suite: TestSuite) -> None:
    """agent.memory.Memory sinifinin varligini kontrol eder."""
    try:
        mem = _require("agent.memory")
        if hasattr(mem, "Memory"):
            suite.record("agent.memory.Memory", True, "mevcut")
        else:
            suite.record("agent.memory.Memory", False, "sinif yok")
    except Exception:
        suite.record("agent.memory", False, "istisna", exc=traceback.format_exc())


# ---------------------------------------------------------------------------
# Ana giris
# ---------------------------------------------------------------------------
def main() -> int:
    root = _ensure_path()
    print(f"Losmanchos duman testi")
    print(f"Kok dizin: {root}")
    print("-" * 60)

    suite = TestSuite()
    test_imports(suite)
    test_config(suite)
    test_parser(suite)
    test_self_model(suite)
    test_render(suite)
    test_memory(suite)

    ok = suite.summary()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
