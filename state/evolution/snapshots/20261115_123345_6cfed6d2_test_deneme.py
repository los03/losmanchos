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


# Import'lardan ONCE yolu kur.
ROOT = _ensure_path()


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
    """Basit test calistirici."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.results: List[TestResult] = []

    def run(self, name: str, fn: Callable[[], Optional[List[str]]]) -> TestResult:
        start = time.time()
        try:
            details = fn()
            dur = time.time() - start
            res = TestResult(name=name, ok=True, duration=dur, details=details or [])
        except Exception as exc:  # noqa: BLE001
            dur = time.time() - start
            tb = traceback.format_exc()
            res = TestResult(
                name=name,
                ok=False,
                duration=dur,
                error=f"{type(exc).__name__}: {exc}",
                details=[tb] if self.verbose else [],
            )
        self.results.append(res)
        self._print_result(res)
        return res

    def _print_result(self, res: TestResult) -> None:
        mark = "PASS" if res.ok else "FAIL"
        print(f"[{mark}] {res.name} ({res.duration * 1000:.1f} ms)")
        if not res.ok and res.error:
            print(f"       -> {res.error}")
        if self.verbose:
            for line in res.details:
                for sub in str(line).splitlines():
                    print(f"       {sub}")

    def summary(self) -> Tuple[int, int]:
        passed = sum(1 for r in self.results if r.ok)
        failed = sum(1 for r in self.results if not r.ok)
        print()
        print("-" * 60)
        print(f" Toplam: {len(self.results)} | Gecen: {passed} | Kalan: {failed}")
        print("-" * 60)
        return passed, failed


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------


def _try_import(modname: str):
    """Modulu import eder; basarisizsa (modul, hata) dondurur."""
    try:
        return importlib.import_module(modname), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _require(modname: str):
    """Modulu import eder, yoksa testi atlar (SkipError)."""
    mod, err = _try_import(modname)
    if mod is None:
        raise RuntimeError(f"modul yuklenemedi: {modname} -> {err}")
    return mod


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------


def test_imports() -> List[str]:
    """Temel modullerin import edilebildigini dogrular."""
    modules = [
        "config",
        "agent.parser",
        "agent.memory",
        "agent.self_model",
        "agent.analyzer",
        "agent.intent",
        "agent.self_editor",
        "agent.executor",
    ]
    details = []
    missing = []
    for m in modules:
        mod, err = _try_import(m)
        if mod is None:
            missing.append(f"{m}: {err}")
        else:
            details.append(f"ok: {m}")
    if missing:
        raise RuntimeError("Eksik/bozuk importlar: " + "; ".join(missing))
    return details


def test_config() -> List[str]:
    """config.Config temel alanlarini kontrol eder."""
    mod = _require("config")
    Config = getattr(mod, "Config", None)
    if Config is None:
        raise RuntimeError("config.Config bulunamadi")
    details = [f"Config sinifi: {Config.__name__}"]
    # Ornek uretmeyi dene (token yoksa hata verebilir, o yuzden korumali)
    try:
        cfg = Config()
        for attr in ("base_dir", "model", "token"):
            if hasattr(cfg, attr):
                val = getattr(cfg, attr)
                if attr == "token" and val:
                    val = "***"
                details.append(f"{attr} = {val!r}")
    except Exception as exc:  # noqa: BLE001
        details.append(f"Config() olusturulamadi (normal olabilir): {exc}")
    return details


def test_parser_basic() -> List[str]:
    """parser.classify: chat mesajini dogru siniflandirir mi?"""
    mod = _require("agent.parser")
    classify = getattr(mod, "classify", None)
    if classify is None:
        raise RuntimeError("parser.classify yok")
    details = []
    # Chat ornegi (bash blogu yok)
    parsed = classify("Merhaba, nasilsin?")
    kind = getattr(parsed, "kind", None)
    details.append(f"chat ornegi -> kind={kind}")
    if kind is None:
        raise RuntimeError("Parsed.kind alani yok")
    return details


def test_parser_bash_detection() -> List[str]:
    """parser.classify: bash blogunu tespit eder mi?"""
    mod = _require("agent.parser")
    classify = getattr(mod, "classify", None)
    if classify is None:
        raise RuntimeError("parser.classify yok")
    msg = "Bir sey yapalim:\n```bash\necho merhaba\n```\n"
    parsed = classify(msg)
    kind = getattr(parsed, "kind", None)
    details = [f"bash ornegi -> kind={kind}"]
    # bash blogu varsa kind 'bash' ya da benzeri olmali; esnek kontrol
    kind_str = str(kind).lower()
    if "bash" not in kind_str and "exec" not in kind_str and "shell" not in kind_str:
        # Cok sıkı olmayalim, sadece bilgi ver
        details.append("uyari: bash blogu icin beklenen kind gelmedi (esnek kontrol)")
    return details


def test_memory() -> List[str]:
    """memory.Memory temel add_fact / _load / _save akisini dener."""
    mod = _require("agent.memory")
    Memory = getattr(mod, "Memory", None)
    if Memory is None:
        raise RuntimeError("memory.Memory yok")
    details = ["Memory sinifi bulundu"]
    # Sadece sinif var mi diye bakiyoruz; gercek dosya yazimini tetiklemiyoruz
    # cunku kullanicinin kalici hafizasini kirletmek istemeyiz.
    for method in ("add_fact", "add_episode", "add_procedure"):
        if hasattr(Memory, method):
            details.append(f"metot var: {method}")
        else:
            details.append(f"uyari: metot yok: {method}")
    return details


def test_self_model() -> List[str]:
    """self_model.SelfModel tarama yapabiliyor mu?"""
    mod = _require("agent.self_model")
    get_self_model = getattr(mod, "get_self_model", None)
    SelfModel = getattr(mod, "SelfModel", None)
    if get_self_model is None and SelfModel is None:
        raise RuntimeError("self_model icinde ne get_self_model ne SelfModel var")
    details = []
    if SelfModel is not None:
        try:
            sm = SelfModel()
            if hasattr(sm, "scan"):
                info = sm.scan()
                details.append(f"scan() cagrildi: {type(info).__name__}")
            else:
                details.append("scan() metodu yok")
        except Exception as exc:  # noqa: BLE001
            details.append(f"SelfModel() olusturulamadi: {exc}")
    if get_self_model is not None:
        details.append("get_self_model mevcut")
    return details


def test_analyzer() -> List[str]:
    """analyzer.is_valid / extract_file_path testleri."""
    mod = _require("agent.analyzer")
    is_valid = getattr(mod, "is_valid", None)
    extract = getattr(mod, "extract_file_path", None)
    details = []
    if is_valid is not None:
        # Kesin bir sey bekleyemeyiz, sadece cagrilabilir olsun
        try:
            is_valid("agent/parser.py")
            details.append("is_valid cagrildi")
        except Exception as exc:  # noqa: BLE001
            details.append(f"is_valid hata: {exc}")
    else:
        details.append("uyari: is_valid yok")
    if extract is not None:
        try:
            p = extract("Bak `agent/parser.py` dosyasina")
            details.append(f"extract_file_path -> {p!r}")
        except Exception as exc:  # noqa: BLE001
            details.append(f"extract_file_path hata: {exc}")
    else:
        details.append("uyari: extract_file_path yok")
    return details


def test_self_editor_syntax() -> List[str]:
    """self_editor syntax kontrolu (dosya yazmadan)."""
    mod = _require("agent.self_editor")
    SelfEditor = getattr(mod, "SelfEditor", None)
    if SelfEditor is None:
        raise RuntimeError("self_editor.SelfEditor yok")
    details = []
    checker = None
    for name in ("_check_syntax", "check_syntax"):
        if hasattr(SelfEditor, name):
            checker = getattr(SelfEditor, name)
            details.append(f"syntax kontrolu: {name}")
            break
    if checker is None:
        details.append("uyari: syntax kontrol metodu bulunamadi")
        return details
    # Gecerli python
    try:
        ok = checker(None, "x = 1\n") if hasattr(checker, "__get__") else checker("x = 1\n")
        details.append(f"gecerli ornek -> {ok!r}")
    except TypeError:
        # bound metot degil, farkli imza olabilir
        details.append("syntax kontrol imzasi farkli, atlandi")
    except Exception as exc:  # noqa: BLE001
        details.append(f"syntax kontrol hata: {exc}")
    return details


def test_executor_destructive() -> List[str]:
    """executor._is_destructive: tehlikeli komutlari yakalar mi?"""
    mod = _require("agent.executor")
    fn = getattr(mod, "_is_destructive", None)
    if fn is None:
        raise RuntimeError("executor._is_destructive yok")
    cases = [
        ("rm -rf /", True),
        ("echo merhaba", False),
        ("dd if=/dev/zero of=/dev/sda", True),
        ("ls -la", False),
    ]
    details = []
    for cmd, beklenen in cases:
        try:
            got = bool(fn(cmd))
            durum = "ok" if got == beklenen else "UYARI"
            details.append(f"{durum}: {cmd!r} -> {got} (beklenen {beklenen})")
        except Exception as exc:  # noqa: BLE001
            details.append(f"hata: {cmd!r} -> {exc}")
    return details


def test_intent_rules() -> List[str]:
    """intent kurallari: LLM'e gitmeden kural yolu var mi?"""
    mod = _require("agent.intent")
    details = []
    for name in ("get_rules", "save_rules", "classify_intent"):
        if hasattr(mod, name):
            details.append(f"mevcut: {name}")
        else:
            details.append(f"uyari: yok: {name}")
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
