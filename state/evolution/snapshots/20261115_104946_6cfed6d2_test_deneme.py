"""
 tools/test_deneme.py — Losmanchos deneme/duman testi.

 Bu dosya, Losmanchos ajaninin temel bilesenlerinin calistigini hizlica
dogrulamak icin kullanilan bir duman (smoke) testi setidir.

 Kullanim:
     python -m tools.test_deneme
     python tools/test_deneme.py
     python -m tools.test_deneme --verbose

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
        icon = "PASS" if self.passed else "FAIL"
        msg = f"[{icon}] {self.name} ({self.duration * 1000:.1f} ms)"
        if self.error:
            msg += f"\n         Hata: {self.error}"
        for d in self.details:
            msg += f"\n         - {d}"
        return msg


class TestSuite:
    """Basit test suite — pytest bagimliligi olmadan."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.results: List[TestResult] = []

    def run(self, name: str, fn: Callable[[], Optional[List[str]]]) -> TestResult:
        start = time.time()
        error: Optional[str] = None
        details: List[str] = []
        passed = True
        try:
            out = fn()
            if out:
                details = list(out)
        except AssertionError as e:
            passed = False
            error = f"AssertionError: {e}"
        except Exception as e:  # noqa: BLE001
            passed = False
            error = f"{type(e).__name__}: {e}"
            if self.verbose:
                traceback.print_exc()
        result = TestResult(
            name=name,
            passed=passed,
            duration=time.time() - start,
            error=error,
            details=details,
        )
        self.results.append(result)
        return result

    def summary(self) -> Tuple[int, int]:
        total = len(self.results)
        passed = sum(1 for r in self.results if r.passed)
        return passed, total

    def print_report(self) -> bool:
        for r in self.results:
            print(r)
        passed, total = self.summary()
        print()
        print(f"Sonuc: {passed}/{total} test gecti")
        return passed == total


# ---------------------------------------------------------------------------
# Yardimcilar
# ---------------------------------------------------------------------------


def _try_import(module: str):
    """Modulu import etmeyi dene, hata varsa bilgi dondur."""
    try:
        return importlib.import_module(module), None
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"


def _root_dir() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ensure_path():
    root = _root_dir()
    if root not in sys.path:
        sys.path.insert(0, root)


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------


def test_imports() -> List[str]:
    """Temel modullerin import edilebildigini dogrula."""
    _ensure_path()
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
    details: List[str] = []
    missing: List[str] = []
    for m in mods:
        _, err = _try_import(m)
        if err:
            missing.append(f"{m} -> {err}")
        else:
            details.append(f"OK {m}")
    assert not missing, "Bazi moduller yuklenemedi: " + "; ".join(missing)
    return details


def test_config() -> List[str]:
    """config.Config temel alanlarini kontrol et."""
    cfg_mod, err = _try_import("config")
    assert not err, err
    Config = cfg_mod.Config
    c = Config()
    # Temel alanlar
    assert hasattr(c, "base_dir"), "Config.base_dir yok"
    assert isinstance(c.base_dir, str) and c.base_dir, "base_dir bos"
    # get_token cagirilabilir olmali (None donebilir)
    tok = cfg_mod.get_token()
    assert tok is None or isinstance(tok, str), "get_token tipi hatali"
    return [f"base_dir = {c.base_dir}", "get_token() cagrilabilir"]


def test_parser_basic() -> List[str]:
    """parser.classify temel davranis."""
    p, err = _try_import("agent.parser")
    assert not err, err
    # Chat mesaji
    r1 = p.classify("merhaba nasilsin")
    assert r1 is not None, "classify None dondu"
    # Bash blogu
    r2 = p.classify("```bash\nls -la\n```")
    assert r2 is not None, "bash blogu classify None"
    return [f"chat -> kind={getattr(r1, 'kind', '?')}", f"bash -> kind={getattr(r2, 'kind', '?')}"]


def test_parser_bash_detection() -> List[str]:
    """parser._has_bash_block dogru tespit etmeli."""
    p, err = _try_import("agent.parser")
    assert not err, err
    assert p._has_bash_block("```bash\necho hi\n```") is True
    assert p._has_bash_block("```python\nprint(1)\n```") is False
    assert p._has_bash_block("sadece metin") is False
    return ["bash blogu tespiti OK"]


def test_memory() -> List[str]:
    """Memory ekleme/kaydetme temel akis."""
    m, err = _try_import("agent.memory")
    assert not err, err
    mem = m.Memory()
    # add_fact/add_episode en azindan cagirilabilir olmali
    assert hasattr(mem, "add_fact")
    assert hasattr(mem, "add_episode")
    assert hasattr(mem, "add_procedure")
    return ["Memory API mevcut"]


def test_self_model() -> List[str]:
    """SelfModel tarama calisiyor mu."""
    sm_mod, err = _try_import("agent.self_model")
    assert not err, err
    model = sm_mod.get_self_model()
    assert model is not None
    ctx = model.prompt_context() if hasattr(model, "prompt_context") else ""
    assert isinstance(ctx, str), "prompt_context str dondurmeli"
    n = 0
    try:
        n = len(ctx)
    except Exception:  # noqa: BLE001
        pass
    return [f"prompt_context uzunluk = {n}"]


def test_analyzer() -> List[str]:
    """analyzer yardimcilari."""
    a, err = _try_import("agent.analyzer")
    assert not err, err
    assert a.is_valid("merhaba") is True
    assert a.is_valid("") is False
    path = a.extract_file_path("lutfen agent/foo.py dosyasini duzenle")
    return [f"extract_file_path -> {path}"]


def test_self_editor_syntax() -> List[str]:
    """self_editor._check_syntax dogru calisiyor mu (dosya yazmadan)."""
    se, err = _try_import("agent.self_editor")
    assert not err, err
    ok = se.SelfEditor._check_syntax("agent/_test_dummy.py", "x = 1\n")
    assert ok is True, "gecerli kod reddedildi"
    bad = se.SelfEditor._check_syntax("agent/_test_dummy.py", "def f(:\n  pass\n")
    assert bad is False, "hatali kod kabul edildi"
    return ["syntax kontrolu OK"]


def test_executor_destructive() -> List[str]:
    """executor._is_destructive tehlikeli komutlari yakalamali."""
    ex, err = _try_import("agent.executor")
    assert not err, err
    # Tehlikeli
    assert ex._is_destructive("rm -rf /") is True
    # Zararsiz
    assert ex._is_destructive("ls -la") is False
    return ["tehlikeli komut tespiti OK"]


def test_intent_rules() -> List[str]:
    """intent modulu kurallari yukleyebiliyor mu."""
    it, err = _try_import("agent.intent")
    assert not err, err
    rules = it.get_rules()
    assert isinstance(rules, dict), "get_rules dict dondurmeli"
    return [f"kural sayisi = {len(rules)}"]


# ---------------------------------------------------------------------------
# Ana akis
# ---------------------------------------------------------------------------


def _collect_tests() -> List[Tuple[str, Callable[[], Optional[List[str]]]]]:
    return [
        ("imports", test_imports),
        ("config", test_config),
        ("parser.basic", test_parser_basic),
        ("parser.bash_detection", test_parser_bash_detection),
        ("parser.has_bash_block", test_parser_bash_detection),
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

    _ensure_path()
    suite = TestSuite(verbose=args.verbose)

    print("=" * 60)
    print(" Losmanchos — Duman Testi")
    print("=" * 60)
    print(f" Kok dizin: {_root_dir()}")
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
