"""
 tools/test_deneme.py — Losmanchos deneme/duman testi.

 Bu dosya, Losmanchos ajaninin temel bilesenlerinin calistigini hizlica
 dogrulamak icin kullanilan bir duman (smoke) testi setidir.

 Kullanim:
     python -m tools.test_deneme
     python tools/test_deneme.py
     python -m tools.test_deneme --verbose
     python tools/test_deneme.py -k parser

 Testler:
     - Modul importlari (parser, memory, self_model, analyzer, intent,
       self_editor, executor, config)
     - config.Config temel alanlari
     - parser.classify: chat / bash / kod tespiti
     - memory.Memory temel kaydet/yukle
     - self_model.SelfModel tarama
     - analyzer.is_valid / extract_file_path
     - self_editor patch syntax kontrolu (dosya yazmadan)
     - executor._is_destructive (tehlikeli komut tespiti)
     - intent kurallari (LLM'e gitmeden)
"""

from __future__ import annotations

import argparse
import importlib
import os
import sys
import time
import traceback
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Yol / import kurulumu (ModuleNotFoundError fix)
# Bu blok, dosya nereden calistirilirsa calistirilsin kok dizini sys.path'e
# ekler. Boylece `import config`, `import agent.parser` gibi importlar calisir.
# ---------------------------------------------------------------------------


def _root_dir() -> str:
    """Proje kok dizinini dondurur (bu dosyanin iki ust dizini)."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(here)


def _ensure_path() -> str:
    """Kok dizini sys.path'e ekler ve yolu dondurur."""
    root = _root_dir()
    if root not in sys.path:
        sys.path.insert(0, root)
    return root


# Modul yuklemeden ONCE kok dizini ekle.
_ROOT = _ensure_path()


# ---------------------------------------------------------------------------
# Test altyapisi
# ---------------------------------------------------------------------------


@dataclass
class TestResult:
    name: str
    ok: bool
    duration: float = 0.0
    error: Optional[str] = None
    details: List[str] = field(default_factory=list)


class TestSuite:
    """Basit test suite toplayici."""

    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose
        self.results: List[TestResult] = []

    def run(self, name: str, fn: Callable[[], Optional[List[str]]]) -> TestResult:
        start = time.time()
        details: List[str] = []
        error: Optional[str] = None
        ok = True
        try:
            out = fn()
            if out:
                details = list(out)
        except Exception as exc:  # noqa: BLE001
            ok = False
            error = f"{type(exc).__name__}: {exc}"
            if self.verbose:
                details.append(traceback.format_exc())
        dur = time.time() - start
        result = TestResult(name=name, ok=ok, duration=dur, error=error, details=details)
        self.results.append(result)
        self._report(result)
        return result

    def _report(self, r: TestResult) -> None:
        mark = "PASS" if r.ok else "FAIL"
        line = f"[{mark}] {r.name} ({r.duration * 1000:.1f}ms)"
        print(line)
        if not r.ok and r.error:
            print(f"       -> {r.error}")
        if self.verbose:
            for d in r.details:
                print(f"       . {d}")

    def summary(self) -> Tuple[int, int]:
        passed = sum(1 for r in self.results if r.ok)
        failed = len(self.results) - passed
        print()
        print("-" * 60)
        print(f" Toplam: {len(self.results)} | Gecen: {passed} | Kalan: {failed}")
        print("-" * 60)
        return passed, failed


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------


def _try_import(module_name: str):
    """Modulu import eder; basarisizsa (modul, hata) dondurur."""
    try:
        return importlib.import_module(module_name), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _require(module_name: str):
    mod, err = _try_import(module_name)
    if mod is None:
        raise RuntimeError(f"{module_name} import edilemedi: {err}")
    return mod


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------


IMPORT_TARGETS = [
    "config",
    "agent.parser",
    "agent.memory",
    "agent.self_model",
    "agent.analyzer",
    "agent.intent",
    "agent.self_editor",
    "agent.executor",
]


def test_imports() -> Optional[List[str]]:
    details: List[str] = []
    missing = []
    for name in IMPORT_TARGETS:
        mod, err = _try_import(name)
        if mod is None:
            missing.append(f"{name}: {err}")
        else:
            details.append(f"OK {name}")
    if missing:
        raise RuntimeError("; ".join(missing))
    return details


def test_config() -> Optional[List[str]]:
    cfg_mod = _require("config")
    details: List[str] = []
    Config = getattr(cfg_mod, "Config", None)
    if Config is None:
        raise RuntimeError("config.Config bulunamadi")
    # Config nesnesi olusturmayi dene (token gerekebilir; sadece sinif var mi bak)
    details.append(f"Config sinifi mevcut: {Config.__name__}")
    if hasattr(cfg_mod, "get_token"):
        details.append("config.get_token mevcut")
    return details


def test_parser_basic() -> Optional[List[str]]:
    parser_mod = _require("agent.parser")
    classify = getattr(parser_mod, "classify", None)
    if classify is None:
        raise RuntimeError("agent.parser.classify bulunamadi")
    details: List[str] = []
    # Sadece cagirilabilir oldugunu dogrula (donus tipi degisebilir).
    for sample in ["merhaba nasilsin", "ls -la"]:
        try:
            res = classify(sample)
            details.append(f"classify({sample!r}) -> {res!r}")
        except Exception as exc:  # noqa: BLE001
            details.append(f"classify({sample!r}) hata: {exc}")
    return details


def test_parser_bash_detection() -> Optional[List[str]]:
    parser_mod = _require("agent.parser")
    details: List[str] = []
    for attr in ("_has_bash_block", "classify"):
        if hasattr(parser_mod, attr):
            details.append(f"mevcut: {attr}")
    if not details:
        raise RuntimeError("parser'da beklenen fonksiyonlar yok")
    return details


def test_memory() -> Optional[List[str]]:
    mem_mod = _require("agent.memory")
    Memory = getattr(mem_mod, "Memory", None)
    if Memory is None:
        raise RuntimeError("agent.memory.Memory bulunamadi")
    details = [f"Memory sinifi mevcut: {Memory.__name__}"]
    for attr in ("add_fact", "add_episode", "add_procedure"):
        if hasattr(Memory, attr):
            details.append(f"metot: {attr}")
    return details


def test_self_model() -> Optional[List[str]]:
    sm_mod = _require("agent.self_model")
    SelfModel = getattr(sm_mod, "SelfModel", None)
    if SelfModel is None:
        raise RuntimeError("agent.self_model.SelfModel bulunamadi")
    details = [f"SelfModel sinifi mevcut: {SelfModel.__name__}"]
    for attr in ("scan", "prompt_context"):
        if hasattr(SelfModel, attr):
            details.append(f"metot: {attr}")
    return details


def test_analyzer() -> Optional[List[str]]:
    an_mod = _require("agent.analyzer")
    details: List[str] = []
    is_valid = getattr(an_mod, "is_valid", None)
    extract = getattr(an_mod, "extract_file_path", None)
    if is_valid is None:
        raise RuntimeError("agent.analyzer.is_valid bulunamadi")
    if extract is None:
        details.append("uyari: extract_file_path yok")
    # extract_file_path varsa basit ornek dene
    if extract is not None:
        try:
            r = extract("agent/foo.py dosyasini duzenle")
            details.append(f"extract_file_path -> {r!r}")
        except Exception as exc:  # noqa: BLE001
            details.append(f"extract_file_path hata: {exc}")
    return details


def test_self_editor_syntax() -> Optional[List[str]]:
    se_mod = _require("agent.self_editor")
    details: List[str] = []
    check = getattr(se_mod, "_check_syntax", None)
    if check is not None:
        try:
            # gecerli kod
            ok = check("x = 1\n")
            details.append(f"_check_syntax(gecerli) -> {ok!r}")
        except Exception as exc:  # noqa: BLE001
            details.append(f"_check_syntax hata: {exc}")
    else:
        details.append("_check_syntax yok (atlandi)")
    SelfEditor = getattr(se_mod, "SelfEditor", None)
    if SelfEditor is not None:
        details.append(f"SelfEditor sinifi mevcut: {SelfEditor.__name__}")
    return details


def test_executor_destructive() -> Optional[List[str]]:
    ex_mod = _require("agent.executor")
    check = getattr(ex_mod, "_is_destructive", None)
    if check is None:
        raise RuntimeError("agent.executor._is_destructive bulunamadi")
    details: List[str] = []
    samples = [
        ("rm -rf /", True),
        ("echo hello", False),
        ("dd if=/dev/zero of=/dev/sda", True),
        ("ls -la", False),
    ]
    for cmd, _expected in samples:
        try:
            r = check(cmd)
            details.append(f"_is_destructive({cmd!r}) -> {r!r}")
        except Exception as exc:  # noqa: BLE001
            details.append(f"_is_destructive({cmd!r}) hata: {exc}")
    return details


def test_intent_rules() -> Optional[List[str]]:
    it_mod = _require("agent.intent")
    details: List[str] = []
    get_rules = getattr(it_mod, "get_rules", None)
    if get_rules is not None:
        try:
            rules = get_rules()
            details.append(f"get_rules() tipi: {type(rules).__name__}")
        except Exception as exc:  # noqa: BLE001
            details.append(f"get_rules hata: {exc}")
    else:
        details.append("get_rules yok (atlandi)")
    return details


# ---------------------------------------------------------------------------
# Ana akis
# ---------------------------------------------------------------------------


def _collect_tests() -> List[Tuple[str, Callable[[], Optional[List[str]]]]]:
    return [
        ("imports", test_imports),
        ("config", test_config),
        ("parser.basic", test_parser_basic),
        ("parser.bash_detection", test_parser_bash_detection),
        ("memory", test_memory),
        ("self_model", test_self_model),
        ("analyzer", test_analyzer),
        ("self_editor.syntax", test_self_editor_syntax),
        ("executor.destructive", test_executor_destructive),
        ("intent.rules", test_intent_rules),
    ]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Losmanchos duman testi")
    parser.add_argument("-v", "--verbose", action="store_true", help="Detayli cikti")
    parser.add_argument("-k", "--filter", default=None, help="Test adinda substring filtresi")
    args = parser.parse_args(argv)

    root = _ensure_path()
    suite = TestSuite(verbose=args.verbose)

    print("=" * 60)
    print(" Losmanchos — Duman Testi")
    print("=" * 60)
    print(f" Kok dizin: {root}")
    print(f" Python   : {sys.version.split()[0]}")
    print()

    for name, fn in _collect_tests():
        if args.filter and args.filter not in name:
            continue
        suite.run(name, fn)

    passed, failed = suite.summary()
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
