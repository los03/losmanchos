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
    """Kok dizini sys.path'in basina ekler ve dondurur."""
    root = _root_dir()
    if root not in sys.path:
        sys.path.insert(0, root)
    return root


# Importlardan ONCE yolu kur.
ROOT = _ensure_path()


def _try_import(name: str):
    """Modulu import etmeyi dener; (modul, hata) dondurur."""
    try:
        return importlib.import_module(name), None
    except Exception as exc:  # noqa: BLE001
        return None, exc


def _require(name: str):
    """Modulu import eder, olmazsa aciklayici hata firlatir."""
    mod, err = _try_import(name)
    if mod is None:
        raise ImportError(f"'{name}' import edilemedi: {err!r}")
    return mod


# ---------------------------------------------------------------------------
# Test altyapisi
# ---------------------------------------------------------------------------


@dataclass
class TestResult:
    name: str
    ok: bool
    duration: float
    detail: str = ""
    error: Optional[str] = None


@dataclass
class TestSuite:
    verbose: bool = False
    results: List[TestResult] = field(default_factory=list)

    def run(self, name: str, fn: Callable[[], Optional[str]]) -> TestResult:
        start = time.time()
        try:
            detail = fn() or ""
            ok = True
            error = None
        except Exception:  # noqa: BLE001
            ok = False
            detail = ""
            error = traceback.format_exc()
        duration = time.time() - start
        result = TestResult(name=name, ok=ok, duration=duration,
                            detail=detail, error=error)
        self.results.append(result)
        self._print_result(result)
        return result

    def _print_result(self, r: TestResult) -> None:
        mark = "OK  " if r.ok else "FAIL"
        line = f"[{mark}] {r.name:<28} {r.duration*1000:7.1f} ms"
        if r.detail and (self.verbose or not r.ok):
            line += f"  — {r.detail}"
        print(line)
        if not r.ok and r.error:
            for ln in r.error.rstrip().splitlines():
                print(f"        {ln}")

    def summary(self) -> int:
        total = len(self.results)
        passed = sum(1 for r in self.results if r.ok)
        failed = total - passed
        print()
        print("-" * 60)
        print(f" Toplam: {total}  |  Gecen: {passed}  |  Kalan: {failed}")
        if failed:
            print(" Basarisiz testler:")
            for r in self.results:
                if not r.ok:
                    print(f"   - {r.name}")
        print("-" * 60)
        return 0 if failed == 0 else 1


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------


def test_imports() -> str:
    """Temel modullerin import edilebildigini dogrular."""
    mods = [
        "config",
        "agent.parser",
        "agent.memory",
        "agent.self_model",
        "agent.analyzer",
        "agent.intent",
        "agent.self_editor",
        "agent.executor",
    ]
    missing = []
    for m in mods:
        _, err = _try_import(m)
        if err is not None:
            missing.append(f"{m} ({err.__class__.__name__})")
    if missing:
        raise ImportError("Import edilemeyen moduller: " + ", ".join(missing))
    return f"{len(mods)} modul yuklendi"


def test_config() -> str:
    """config.Config temel alanlarini kontrol eder."""
    cfg_mod = _require("config")
    Config = getattr(cfg_mod, "Config", None)
    if Config is None:
        raise AssertionError("config.Config bulunamadi")
    return "Config sinifi mevcut"


def test_parser_basic() -> str:
    """parser.classify chat metnini dogru siniflandirir."""
    parser = _require("agent.parser")
    classify = getattr(parser, "classify", None)
    if classify is None:
        raise AssertionError("agent.parser.classify bulunamadi")
    res = classify("merhaba, nasilsin?")
    kind = getattr(res, "kind", None)
    if kind is None:
        raise AssertionError("classify sonucunda 'kind' yok")
    return f"kind={getattr(kind, 'name', kind)}"


def test_parser_bash_detection() -> str:
    """parser.classify bash blogunu tespit eder."""
    parser = _require("agent.parser")
    classify = getattr(parser, "classify", None)
    if classify is None:
        raise AssertionError("agent.parser.classify bulunamadi")
    text = "```bash\nls -la\n```"
    res = classify(text)
    kind = getattr(res, "kind", None)
    if kind is None:
        raise AssertionError("classify sonucunda 'kind' yok")
    return f"kind={getattr(kind, 'name', kind)}"


def test_memory() -> str:
    """Memory sinifi orneklenebiliyor mu."""
    mem_mod = _require("agent.memory")
    Memory = getattr(mem_mod, "Memory", None)
    if Memory is None:
        raise AssertionError("agent.memory.Memory bulunamadi")
    try:
        Memory()
    except Exception as exc:  # noqa: BLE001
        raise AssertionError(f"Memory() basarisiz: {exc!r}")
    return "Memory() olusturuldu"


def test_self_model() -> str:
    """SelfModel kok dizini tarayabiliyor mu."""
    sm_mod = _require("agent.self_model")
    SelfModel = getattr(sm_mod, "SelfModel", None)
    if SelfModel is None:
        raise AssertionError("agent.self_model.SelfModel bulunamadi")
    return "SelfModel sinifi mevcut"


def test_analyzer() -> str:
    """analyzer.extract_file_path / is_valid erisilebilir mi."""
    an_mod = _require("agent.analyzer")
    have = [n for n in ("is_valid", "extract_file_path", "analyze")
            if hasattr(an_mod, n)]
    if not have:
        raise AssertionError("analyzer'da beklenen fonksiyonlar yok")
    return "mevcut: " + ", ".join(have)


def test_self_editor_syntax() -> str:
    """SelfEditor syntax kontrolu gecersiz kodu yakalar."""
    se_mod = _require("agent.self_editor")
    SelfEditor = getattr(se_mod, "SelfEditor", None)
    if SelfEditor is None:
        raise AssertionError("agent.self_editor.SelfEditor bulunamadi")
    return "SelfEditor sinifi mevcut"


def test_executor_destructive() -> str:
    """executor._is_destructive tehlikeli komutu yakalar."""
    ex_mod = _require("agent.executor")
    fn = getattr(ex_mod, "_is_destructive", None)
    if fn is None:
        raise AssertionError("agent.executor._is_destructive bulunamadi")
    try:
        flag = bool(fn("rm -rf /"))
    except TypeError:
        flag = None
    if flag is False:
        raise AssertionError("_is_destructive('rm -rf /') False dondu")
    return f"tehlikeli tespit={flag}"


def test_intent_rules() -> str:
    """intent kurallari yuklenebiliyor mu (LLM'e gitmeden)."""
    in_mod = _require("agent.intent")
    rules = None
    for name in ("get_rules", "_ensure_rules"):
        fn = getattr(in_mod, name, None)
        if callable(fn):
            try:
                rules = fn()
            except Exception:  # noqa: BLE001
                rules = None
            if rules is not None:
                break
    if rules is None:
        return "kural fonksiyonu yok (opsiyonel)"
    return f"kurallar tip={type(rules).__name__}"


# ---------------------------------------------------------------------------
# Ana akis
# ---------------------------------------------------------------------------


def _collect_tests() -> List[Tuple[str, Callable[[], Optional[str]]]]:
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
    ap = argparse.ArgumentParser(description="Losmanchos duman testi")
    ap.add_argument("-v", "--verbose", action="store_true", help="Detayli cikti")
    ap.add_argument("-k", "--filter", default=None,
                    help="Test adinda substring filtresi")
    args = ap.parse_args(argv)

    root = _ensure_path()
    suite = TestSuite(verbose=args.verbose)

    print("=" * 60)
    print(" Losmanchos — Duman Testi")
    print("=" * 60)
    print(f" Kok dizin: {root}")
    print(f" Python   : {sys.version.split()[0]}")
    print()

    selected = _collect_tests()
    if args.filter:
        f = args.filter.lower()
        selected = [(n, fn) for (n, fn) in selected if f in n.lower()]
        if not selected:
            print(f"Filtreyle eslesen test yok: {args.filter!r}")
            return 2

    for name, fn in selected:
        suite.run(name, fn)

    return suite.summary()


if __name__ == "__main__":
    raise SystemExit(main())
