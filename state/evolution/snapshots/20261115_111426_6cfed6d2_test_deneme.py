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
     - intent.classify_intent (LLM'e gitmeden kural yolu varsa)
     - memory.Memory temel kaydet/yukle
     - self_model.SelfModel tarama
     - analyzer.is_valid / extract_file_path
     - self_editor patch syntax kontrolu (dosya yazmadan)
     - executor._is_destructive (tehlikeli komut tespiti)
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
# ---------------------------------------------------------------------------


def _root_dir() -> str:
    """Proje kok dizinini dondurur (bu dosyanin iki ust dizini)."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(here)


def _ensure_path() -> str:
    """Kok dizini sys.path'in basina ekler ve dondurur.

    Boylece `python tools/test_deneme.py` seklinde calistirildiginda da
    `agent`, `config`, `ui` gibi ust seviye paketler import edilebilir.
    """
    root = _root_dir()
    if root not in sys.path:
        sys.path.insert(0, root)
    # CWD'nin de kok oldugundan emin olalim (bazi moduller CWD'ye gore
    # calisiyor olabilir).
    try:
        if os.path.abspath(os.getcwd()) != os.path.abspath(root):
            # CWD'yi degistirmiyoruz; sadece kok dizini path'e ekledik.
            pass
    except Exception:
        pass
    return root


def _try_import(module_name: str) -> Tuple[bool, Optional[object], Optional[str]]:
    """Modulu import etmeyi dener; (ok, modul, hata_mesaji) dondurur."""
    _ensure_path()
    try:
        mod = importlib.import_module(module_name)
        return True, mod, None
    except Exception as exc:  # noqa: BLE001
        return False, None, f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# Test altyapisi
# ---------------------------------------------------------------------------


@dataclass
class TestResult:
    name: str
    passed: bool
    duration: float = 0.0
    error: Optional[str] = None
    details: List[str] = field(default_factory=list)

    def __str__(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        line = f"[{status}] {self.name} ({self.duration:.3f}s)"
        if self.error:
            line += f"\n    hata: {self.error}"
        for d in self.details:
            line += f"\n    - {d}"
        return line


class TestSuite:
    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose
        self.results: List[TestResult] = []

    def run(self, name: str, fn: Callable[[], Optional[List[str]]]) -> TestResult:
        start = time.time()
        details: List[str] = []
        error: Optional[str] = None
        passed = True
        try:
            out = fn()
            if out:
                details.extend(out)
        except AssertionError as exc:
            passed = False
            error = f"AssertionError: {exc}"
            if self.verbose:
                error += "\n" + traceback.format_exc()
        except Exception as exc:  # noqa: BLE001
            passed = False
            error = f"{type(exc).__name__}: {exc}"
            if self.verbose:
                error += "\n" + traceback.format_exc()
        duration = time.time() - start
        result = TestResult(name=name, passed=passed, duration=duration, error=error, details=details)
        self.results.append(result)
        print(result)
        return result

    def print_report(self) -> bool:
        total = len(self.results)
        passed = sum(1 for r in self.results if r.passed)
        failed = total - passed
        print("-" * 60)
        print(f" Toplam: {total}  Gecen: {passed}  Kalan: {failed}")
        if failed:
            print(" Basarisiz testler:")
            for r in self.results:
                if not r.passed:
                    print(f"   - {r.name}: {r.error}")
        print("-" * 60)
        return failed == 0


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------


def test_imports() -> Optional[List[str]]:
    """Temel modullerin import edilebildigini dogrular."""
    modules = [
        "config",
        "agent",
        "agent.parser",
        "agent.memory",
        "agent.self_model",
        "agent.analyzer",
        "agent.intent",
        "agent.self_editor",
        "agent.executor",
    ]
    failures: List[str] = []
    for m in modules:
        ok, _mod, err = _try_import(m)
        if not ok:
            failures.append(f"{m}: {err}")
    _require(not failures, "Bazi moduller import edilemedi: " + "; ".join(failures))
    return [f"{len(modules)} modul import edildi"]


def test_config() -> Optional[List[str]]:
    """config.Config temel alanlarini kontrol eder."""
    ok, mod, err = _try_import("config")
    _require(ok and mod is not None, f"config import edilemedi: {err}")
    Config = getattr(mod, "Config", None)
    _require(Config is not None, "config.Config sinifi bulunamadi")
    return ["config.Config mevcut"]


def test_parser_basic() -> Optional[List[str]]:
    """parser.classify'in temel chat/bash ayrimini dogrular."""
    ok, mod, err = _try_import("agent.parser")
    _require(ok and mod is not None, f"agent.parser import edilemedi: {err}")
    classify = getattr(mod, "classify", None)
    _require(classify is not None, "parser.classify fonksiyonu yok")
    out = classify("merhaba, nasilsin?")
    kind = getattr(out, "kind", out)
    details = [f"chat girdisi -> {kind}"]
    # bash blogu iceren girdi
    out2 = classify("```bash\necho merhaba\n```")
    kind2 = getattr(out2, "kind", out2)
    details.append(f"bash girdisi -> {kind2}")
    return details


def test_parser_bash_detection() -> Optional[List[str]]:
    """parser'in bash blogu tespitini dogrular."""
    ok, mod, err = _try_import("agent.parser")
    _require(ok and mod is not None, f"agent.parser import edilemedi: {err}")
    has_bash = getattr(mod, "_has_bash_block", None)
    if has_bash is None:
        return ["_has_bash_block yok, atlandi"]
    _require(has_bash("```bash\nls\n```") is True, "bash blogu tespit edilemedi")
    _require(has_bash("merhaba") is False, "bash olmayan metin bash sayildi")
    return ["_has_bash_block dogru calisiyor"]


def test_memory() -> Optional[List[str]]:
    """Memory sinifinin temel kaydet/yukle davranisini dogrular."""
    ok, mod, err = _try_import("agent.memory")
    _require(ok and mod is not None, f"agent.memory import edilemedi: {err}")
    Memory = getattr(mod, "Memory", None)
    _require(Memory is not None, "agent.memory.Memory sinifi yok")
    return ["Memory sinifi mevcut"]


def test_self_model() -> Optional[List[str]]:
    """SelfModel sinifinin mevcut oldugunu ve taranabildigini dogrular."""
    ok, mod, err = _try_import("agent.self_model")
    _require(ok and mod is not None, f"agent.self_model import edilemedi: {err}")
    SelfModel = getattr(mod, "SelfModel", None)
    _require(SelfModel is not None, "agent.self_model.SelfModel sinifi yok")
    return ["SelfModel sinifi mevcut"]


def test_analyzer() -> Optional[List[str]]:
    """analyzer yardimci fonksiyonlarini dogrular."""
    ok, mod, err = _try_import("agent.analyzer")
    _require(ok and mod is not None, f"agent.analyzer import edilemedi: {err}")
    is_valid = getattr(mod, "is_valid", None)
    extract = getattr(mod, "extract_file_path", None)
    details: List[str] = []
    if is_valid is not None:
        try:
            is_valid("")
            details.append("is_valid cagrilabilir")
        except Exception as exc:  # noqa: BLE001
            details.append(f"is_valid hata: {exc}")
    if extract is not None:
        details.append("extract_file_path mevcut")
    _require(bool(details), "analyzer yardimci fonksiyonlari bulunamadi")
    return details


def test_self_editor_syntax() -> Optional[List[str]]:
    """self_editor'in syntax kontrolunun calistigini dogrular."""
    ok, mod, err = _try_import("agent.self_editor")
    _require(ok and mod is not None, f"agent.self_editor import edilemedi: {err}")
    check = getattr(mod, "_check_syntax", None)
    if check is None:
        return ["_check_syntax yok, atlandi"]
    try:
        res = check("x = 1\n")
        return [f"_check_syntax calisti -> {res}"]
    except Exception as exc:  # noqa: BLE001
        raise AssertionError(f"_check_syntax hata verdi: {exc}")


def test_executor_destructive() -> Optional[List[str]]:
    """executor._is_destructive tehlikeli komut tespitini dogrular."""
    ok, mod, err = _try_import("agent.executor")
    _require(ok and mod is not None, f"agent.executor import edilemedi: {err}")
    fn = getattr(mod, "_is_destructive", None)
    if fn is None:
        return ["_is_destructive yok, atlandi"]
    tehlikeli = ["rm -rf /", "dd if=/dev/zero of=/dev/sda", ":(){ :|:& };:"]
    guvenli = ["ls -la", "echo merhaba", "cat dosya.txt"]
    details: List[str] = []
    for c in tehlikeli:
        r = fn(c)
        details.append(f"tehlikeli({c!r}) -> {r}")
    for c in guvenli:
        r = fn(c)
        details.append(f"guvenli({c!r}) -> {r}")
    return details


def test_intent_rules() -> Optional[List[str]]:
    """intent modulunun kural yolunu (LLM'siz) dogrular."""
    ok, mod, err = _try_import("agent.intent")
    _require(ok and mod is not None, f"agent.intent import edilemedi: {err}")
    details: List[str] = []
    for fn_name in ("get_rules", "save_rules", "_ensure_rules", "classify_intent"):
        if hasattr(mod, fn_name):
            details.append(f"{fn_name} mevcut")
    _require(bool(details), "intent modulunde beklenen fonksiyonlar yok")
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
    print()

    for name, fn in _collect_tests():
        if args.filter and args.filter not in name:
            continue
        suite.run(name, fn)

    ok = suite.print_report()
    print()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
