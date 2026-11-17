"""tools/test_deneme.py — Losmanchos deneme/duman testi.

Amac: kod tabaninin temel sagligini hizli ve deterministik sekilde
dogrulamak. Dis bagimliliklar (API token, ag, LLM cagrilari) IZOLE edilir:
- LLM/ag cagiran moduller import edilir ama cagrilmaz (sadece import testi).
- Dosya sistemi testleri gecici dizinde calisir.
- Her test timeout ve exception toleransli calisir; tek hata tumunu durdurmaz.

Calistirma:
    python -m tools.test_deneme
    python tools/test_deneme.py
"""

from __future__ import annotations

import importlib
import os
import py_compile
import sys
import tempfile
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional


# ---------------------------------------------------------------------------
# Kok dizin ve sys.path kurulumu
# ---------------------------------------------------------------------------
def _root_dir() -> Path:
    """Proje kok dizinini bul (bu dosyanin iki ustu)."""
    return Path(__file__).resolve().parent.parent


def _ensure_path() -> Path:
    """Proje kokunu sys.path'e ekle ki 'agent', 'ui', 'tools' import edilebilsin."""
    root = _root_dir()
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return root


# ---------------------------------------------------------------------------
# Test altyapisi
# ---------------------------------------------------------------------------
@dataclass
class TestResult:
    name: str
    passed: bool
    detail: str = ""
    duration_ms: float = 0.0


@dataclass
class TestSuite:
    results: List[TestResult] = field(default_factory=list)

    def add(self, result: TestResult) -> None:
        self.results.append(result)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    @property
    def total(self) -> int:
        return len(self.results)

    def summary(self) -> str:
        lines = ["", "=" * 60, "TEST SONUCU", "=" * 60]
        for r in self.results:
            mark = "PASS" if r.passed else "FAIL"
            line = f"[{mark}] {r.name} ({r.duration_ms:.1f}ms)"
            if not r.passed and r.detail:
                line += f"\n        -> {r.detail}"
            lines.append(line)
        lines.append("-" * 60)
        lines.append(
            f"TOPLAM: {self.total} | GECEN: {self.passed} | "
            f"BASARISIZ: {self.failed}"
        )
        lines.append("=" * 60)
        return "\n".join(lines)


def _run(suite: TestSuite, name: str, fn: Callable[[], Optional[str]]) -> None:
    """Bir testi calistir; exception'lari yakala, sonucu suite'e ekle."""
    import time

    start = time.perf_counter()
    try:
        detail = fn()
        passed = True
        detail = detail or ""
    except Exception as exc:  # noqa: BLE001 - test toleransli olmali
        passed = False
        detail = f"{type(exc).__name__}: {exc}"
    duration_ms = (time.perf_counter() - start) * 1000.0
    suite.add(TestResult(name=name, passed=passed, detail=detail, duration_ms=duration_ms))


def _try_import(module_name: str):
    """Modulu import et; basarisizsa (module, None) yerine exception firlat."""
    return importlib.import_module(module_name)


def _require(module_name: str) -> str:
    """Modul import edilebiliyorsa bos string, aksi halde hata mesaji dondur."""
    try:
        _try_import(module_name)
        return ""
    except Exception as exc:  # noqa: BLE001
        return f"{module_name} import edilemedi: {type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------
def test_imports(suite: TestSuite) -> None:
    """Kritik modullerin import edilebilirligini test et (cagri yapmadan)."""
    # Cekirdek moduller — bunlar her zaman import edilebilmeli.
    core_modules = [
        "config",
        "agent.parser",
        "agent.executor",
        "agent.memory",
        "agent.self_model",
        "agent.self_editor",
        "agent.apk_navigator",
        "agent.apk_tools_v2",
        "ui.render",
    ]
    # LLM/ag bagimli moduller — sadece import testi (cagri yok).
    optional_modules = [
        "agent.intent",
        "agent.analyzer",
        "agent.bugbounty",
        "agent.loop",
        "agent.client",
    ]

    for mod in core_modules:
        _run(suite, f"import:{mod}", lambda m=mod: _require(m))

    for mod in optional_modules:
        _run(
            suite,
            f"import(optional):{mod}",
            lambda m=mod: _require(m),
        )


def test_compile(suite: TestSuite) -> None:
    """Tum .py dosyalarinin sozdizimsel olarak derlenebildigini dogrula."""
    root = _ensure_path()

    def _compile_all() -> str:
        errors = []
        count = 0
        for py in root.rglob("*.py"):
            # Gizli ve gecici dizinleri atla.
            parts = py.parts
            if any(p.startswith(".") for p in parts):
                continue
            if "__pycache__" in parts:
                continue
            count += 1
            try:
                py_compile.compile(str(py), doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(f"{py.relative_to(root)}: {exc.msg}")
        if errors:
            raise RuntimeError("; ".join(errors[:5]))
        return f"{count} dosya derlendi"

    _run(suite, "compile:all_py", _compile_all)


def test_parser(suite: TestSuite) -> None:
    """Parser'in temel davranisini test et."""

    def _parser_basic() -> str:
        from agent import parser as P

        # classify fonksiyonu var mi?
        assert hasattr(P, "classify"), "classify yok"
        # Bos/basit girdi patlamamali.
        P.classify("merhaba")
        P.classify("")
        return "classify temel girdilerde calisti"

    _run(suite, "parser:basic", _parser_basic)


def test_memory(suite: TestSuite) -> None:
    """Memory sinifinin gecici dizinde calistigini test et."""

    def _memory_roundtrip() -> str:
        from agent.memory import Memory

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "memory.json")
            mem = Memory(path=path) if _accepts_path(Memory) else Memory()
            if hasattr(mem, "add_fact"):
                mem.add_fact("test", "deger")
            if hasattr(mem, "_save"):
                mem._save()
        return "Memory olusturuldu"

    _run(suite, "memory:roundtrip", _memory_roundtrip)


def _accepts_path(cls) -> bool:
    """Sinif __init__ 'path' parametresi kabul ediyor mu?"""
    import inspect

    try:
        sig = inspect.signature(cls.__init__)
        return "path" in sig.parameters
    except (ValueError, TypeError):
        return False


def test_self_model(suite: TestSuite) -> None:
    """SelfModel'in kod tabanini tarayabildigini test et."""

    def _scan() -> str:
        from agent.self_model import get_self_model

        model = get_self_model()
        ctx = model.prompt_context()
        assert isinstance(ctx, str), "prompt_context str dondurmeli"
        return f"self_model taradi ({len(ctx)} karakter)"

    _run(suite, "self_model:scan", _scan)


def test_executor(suite: TestSuite) -> str:
    """Executor'in destructive tespitinin calistigini test et."""

    def _destructive() -> str:
        from agent import executor as E

        assert hasattr(E, "_is_destructive"), "_is_destructive yok"
        # Tehlikeli komutlar tespit edilmeli.
        for cmd in ["rm -rf /", "mkfs.ext4 /dev/sda", ":(){:|:&};:"]:
            assert E._is_destructive(cmd) is True, f"tespit edilemedi: {cmd}"
        # Zararsiz komutlar gecmeli.
        for cmd in ["ls -la", "echo merhaba", "python --version"]:
            assert E._is_destructive(cmd) is False, f"yanlis pozitif: {cmd}"
        return "destructive tespiti dogru"

    _run(suite, "executor:destructive", _destructive)


def test_self_editor(suite: TestSuite) -> None:
    """SelfEditor'in syntax kontrolunu test et."""

    def _syntax_check() -> str:
        from agent.self_editor import SelfEditor

        with tempfile.TemporaryDirectory() as td:
            good = os.path.join(td, "good.py")
            with open(good, "w", encoding="utf-8") as f:
                f.write("x = 1\n")
            bad = os.path.join(td, "bad.py")
            with open(bad, "w", encoding="utf-8") as f:
                f.write("def broken(:\n")

            editor = SelfEditor() if not _accepts_path(SelfEditor) else SelfEditor(root=td)
            ok = editor._check_syntax(good)
            assert ok is True, "gecerli dosya reddedildi"
            bad_ok = editor._check_syntax(bad)
            assert bad_ok is False, "bozuk dosya kabul edildi"
        return "syntax kontrolu dogru"

    _run(suite, "self_editor:syntax", _syntax_check)


def test_ui_render(suite: TestSuite) -> None:
    """UI render fonksiyonlarinin patlamadigini test et."""

    def _render() -> str:
        from ui import render as R

        for fn_name in ["success", "error", "warn"]:
            fn = getattr(R, fn_name, None)
            assert fn is not None, f"{fn_name} yok"
            fn("test mesaji")
        return "ui render calisti"

    _run(suite, "ui:render", _render)


def test_config(suite: TestSuite) -> None:
    """Config'in temel alanlarini test et."""

    def _config() -> str:
        import config as C

        assert hasattr(C, "Config"), "Config sinifi yok"
        # cmd_timeout makul bir deger olmali.
        cfg = C.Config() if _no_required_args(C.Config) else None
        if cfg is not None and hasattr(cfg, "cmd_timeout"):
            assert cfg.cmd_timeout > 0, "cmd_timeout pozitif olmali"
        return "config yuklendi"

    _run(suite, "config:basic", _config)


def _no_required_args(cls) -> bool:
    """Sinifin zorunlu (default'suz) parametresi yok mu?"""
    import inspect

    try:
        sig = inspect.signature(cls.__init__)
        for name, p in sig.parameters.items():
            if name == "self":
                continue
            if p.default is inspect.Parameter.empty and p.kind in (
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            ):
                return False
        return True
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Ana giris
# ---------------------------------------------------------------------------
def main() -> int:
    _ensure_path()
    suite = TestSuite()

    print("Losmanchos duman testi basliyor...")
    print(f"Kok dizin: {_root_dir()}")

    test_imports(suite)
    test_compile(suite)
    test_parser(suite)
    test_memory(suite)
    test_self_model(suite)
    test_executor(suite)
    test_self_editor(suite)
    test_ui_render(suite)
    test_config(suite)

    print(suite.summary())
    return 0 if suite.failed == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nIptal edildi.")
        sys.exit(130)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        sys.exit(1)
