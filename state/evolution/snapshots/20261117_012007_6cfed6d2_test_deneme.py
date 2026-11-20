#!/usr/bin/env python3
"""
tools/test_deneme.py — Losmanchos deneme/duman testi.

Bu dosya, Losmanchos ajaninin temel bilesenlerinin import edilebildigini
ve saglikli sekilde baslatilabildigini dogrulayan bir duman testidir.

Ozellikler:
  - Kok dizini __file__ uzerinden hesaplar (kalici sys.path cozumu).
  - Her testi zamanlar ve sureyi raporlar.
  - Basarili/basarisiz/atlanan istatistigi verir.
  - --verbose / -v ile istisna ayrintilarini gosterir.
  - --filter / -f ile test adina gore filtreler.
  - --list / -l ile mevcut testleri listeler.

Kullanim:
    python -m tools.test_deneme
    python tools/test_deneme.py
    python -m tools.test_deneme -v
    python -m tools.test_deneme -f config
    python -m tools.test_deneme --list
"""

import argparse
import importlib
import os
import sys
import time
import traceback
from dataclasses import dataclass, field
from typing import Callable, List, Optional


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
    elapsed: float = 0.0


@dataclass
class TestSuite:
    results: List[TestResult] = field(default_factory=list)

    def record(
        self,
        name: str,
        ok: bool,
        detail: str = "",
        exc: Optional[str] = None,
        elapsed: float = 0.0,
    ) -> None:
        self.results.append(
            TestResult(name=name, ok=ok, detail=detail, exc=exc, elapsed=elapsed)
        )

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.ok)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.ok)

    @property
    def total(self) -> int:
        return len(self.results)

    def print_report(self, verbose: bool = False) -> None:
        print()
        print("=" * 60)
        print("SONUC RAPORU")
        print("=" * 60)
        for r in self.results:
            mark = "PASS" if r.ok else "FAIL"
            line = f"[{mark}] {r.name}  ({r.elapsed * 1000:.1f} ms)"
            if r.detail:
                line += f"  - {r.detail}"
            print(line)
            if not r.ok and r.exc and verbose:
                for exc_line in r.exc.rstrip().splitlines():
                    print(f"        {exc_line}")
        print("-" * 60)
        print(
            f"Toplam: {self.total}  |  Basarili: {self.passed}  |  "
            f"Basarisiz: {self.failed}"
        )
        print("=" * 60)

    def summary(self, verbose: bool = False) -> bool:
        """Raporu yazdirir ve genel basariyi dondurur."""
        self.print_report(verbose=verbose)
        return self.failed == 0


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------
def _try_import(module_name: str):
    """Modulu import etmeyi dener; basariliysa modulu, degilse None doner."""
    try:
        return importlib.import_module(module_name)
    except Exception:
        return None


def _require(module_name: str):
    """Modulu import eder; basarisizsa istisna firlatir."""
    return importlib.import_module(module_name)


def _run(suite: TestSuite, name: str, fn: Callable[[], "tuple[bool, str]"]) -> None:
    """Bir test fonksiyonunu zamanlayarak calistirir ve sonucu kaydeder."""
    start = time.perf_counter()
    try:
        ok, detail = fn()
        elapsed = time.perf_counter() - start
        suite.record(name, ok, detail, elapsed=elapsed)
    except Exception:
        elapsed = time.perf_counter() - start
        suite.record(
            name, False, "istisna", exc=traceback.format_exc(), elapsed=elapsed
        )


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------
def test_imports(suite: TestSuite) -> None:
    """Cekirdek modullerin import edilebildigini kontrol eder."""
    core_modules = [
        "config",
        "agent",
        "agent.client",
        "agent.parser",
        "agent.executor",
        "agent.self_model",
        "ui.render",
    ]
    for mod in core_modules:
        def _check(m=mod):
            m_obj = _try_import(m)
            if m_obj is None:
                return False, f"{m} import edilemedi"
            return True, f"{m} OK"

        _run(suite, f"import:{mod}", _check)


def test_config(suite: TestSuite) -> None:
    """config modulunun Config sinifini ve get_token'i sagladigini kontrol eder."""
    def _check():
        cfg = _require("config")
        missing = []
        if not hasattr(cfg, "Config"):
            missing.append("Config")
        if not hasattr(cfg, "get_token"):
            missing.append("get_token")
        if missing:
            return False, f"eksik: {missing}"
        return True, "Config + get_token mevcut"

    _run(suite, "config", _check)


def test_parser(suite: TestSuite) -> None:
    """agent.parser modulunun temel sembollerini kontrol eder."""
    def _check():
        parser = _require("agent.parser")
        required = ["classify", "Parsed", "Kind"]
        missing = [s for s in required if not hasattr(parser, s)]
        if missing:
            return False, f"eksik: {missing}"
        return True, "classify + Parsed + Kind mevcut"

    _run(suite, "agent.parser", _check)


def test_self_model(suite: TestSuite) -> None:
    """agent.self_model.SelfModel sinifinin varligini kontrol eder."""
    def _check():
        sm = _require("agent.self_model")
        if not hasattr(sm, "SelfModel"):
            return False, "SelfModel sinifi yok"
        if not hasattr(sm, "get_self_model"):
            return False, "get_self_model fonksiyonu yok"
        return True, "SelfModel + get_self_model mevcut"

    _run(suite, "agent.self_model", _check)


def test_render(suite: TestSuite) -> None:
    """ui.render modulunun temel fonksiyonlarini kontrol eder."""
    def _check():
        render = _require("ui.render")
        required = ["success", "error", "warn"]
        missing = [fn for fn in required if not hasattr(render, fn)]
        if missing:
            return False, f"eksik: {missing}"
        return True, "temel fonksiyonlar mevcut"

    _run(suite, "ui.render", _check)


def test_memory(suite: TestSuite) -> None:
    """agent.memory.Memory sinifinin varligini kontrol eder."""
    def _check():
        mem = _require("agent.memory")
        if not hasattr(mem, "Memory"):
            return False, "Memory sinifi yok"
        return True, "Memory mevcut"

    _run(suite, "agent.memory", _check)


def test_executor(suite: TestSuite) -> None:
    """agent.executor modulunun temel sembollerini kontrol eder."""
    def _check():
        ex = _require("agent.executor")
        required = ["ExecResult"]
        missing = [s for s in required if not hasattr(ex, s)]
        if missing:
            return False, f"eksik: {missing}"
        return True, "ExecResult mevcut"

    _run(suite, "agent.executor", _check)


def test_self_tools(suite: TestSuite) -> None:
    """agent.self_tools fonksiyonlarinin varligini kontrol eder."""
    def _check():
        st = _require("agent.self_tools")
        required = [
            "self_read_file",
            "self_edit_file",
            "self_list_files",
            "self_find_symbol",
            "self_run_test",
            "self_rollback",
        ]
        missing = [s for s in required if not hasattr(st, s)]
        if missing:
            return False, f"eksik: {missing}"
        return True, "tum self_tools fonksiyonlari mevcut"

    _run(suite, "agent.self_tools", _check)


# ---------------------------------------------------------------------------
# Test kayit defteri — sira ve isim
# ---------------------------------------------------------------------------
TESTS = [
    ("imports", test_imports),
    ("config", test_config),
    ("parser", test_parser),
    ("self_model", test_self_model),
    ("render", test_render),
    ("memory", test_memory),
    ("executor", test_executor),
    ("self_tools", test_self_tools),
]


# ---------------------------------------------------------------------------
# Ana giris
# ---------------------------------------------------------------------------
def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="test_deneme",
        description="Losmanchos duman testi",
    )
    p.add_argument("-v", "--verbose", action="store_true", help="istisna ayrintilarini goster")
    p.add_argument("-f", "--filter", default=None, help="test adina gore filtrele")
    p.add_argument("-l", "--list", action="store_true", help="mevcut testleri listele")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = _parse_args(argv)

    if args.list:
        print("Mevcut testler:")
        for name, _ in TESTS:
            print(f"  - {name}")
        return 0

    root = _ensure_path()
    print("Losmanchos duman testi")
    print(f"Kok dizin: {root}")
    print(f"Python: {sys.version.split()[0]}")
    print("-" * 60)

    start = time.perf_counter()
    suite = TestSuite()

    selected = TESTS
    if args.filter:
        needle = args.filter.lower()
        selected = [(n, f) for (n, f) in TESTS if needle in n.lower()]
        if not selected:
            print(f"Uyari: '{args.filter}' ile eslesen test yok.")

    for name, fn in selected:
        print(f"> {name}")
        fn(suite)

    total_elapsed = time.perf_counter() - start
    ok = suite.summary(verbose=args.verbose)
    print(f"Toplam sure: {total_elapsed * 1000:.1f} ms")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
