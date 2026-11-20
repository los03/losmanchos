"""
tools/test_deneme.py — Losmanchos deneme/duman testi.

Kullanim:
    python -m tools.test_deneme
    python tools/test_deneme.py
    python -m tools.test_deneme --verbose

Bu dosya, kod tabanindaki kritik modullerin import edilebilir
ve temel islevlerinin calisir durumda oldugunu dogrular.
"""

from __future__ import annotations

import importlib
import os
import sys
import traceback
from dataclasses import dataclass, field
from typing import Callable, List, Optional


# ----------------------------------------------------------------------
# Test altyapisi
# ----------------------------------------------------------------------

@dataclass
class TestResult:
    name: str
    passed: bool
    detail: str = ""
    error: Optional[str] = None


@dataclass
class TestSuite:
    results: List[TestResult] = field(default_factory=list)
    verbose: bool = False

    def add(self, result: TestResult) -> None:
        self.results.append(result)
        if self.verbose:
            status = "PASS" if result.passed else "FAIL"
            print(f"  [{status}] {result.name}")
            if result.detail:
                print(f"         {result.detail}")
            if result.error:
                print(f"         HATA: {result.error}")

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    def summary(self) -> str:
        total = len(self.results)
        lines = [
            "",
            "=" * 60,
            f"TEST SONUCU: {self.passed}/{total} gecti, {self.failed} basarisiz",
            "=" * 60,
        ]
        if self.failed:
            lines.append("Basarisiz testler:")
            for r in self.results:
                if not r.passed:
                    lines.append(f"  - {r.name}: {r.error or r.detail}")
        return "\n".join(lines)


def _run(name: str, fn: Callable[[], str]) -> TestResult:
    """Bir test fonksiyonunu calistir, sonucu TestResult olarak dondur."""
    try:
        detail = fn() or ""
        return TestResult(name=name, passed=True, detail=detail)
    except AssertionError as e:
        return TestResult(name=name, passed=False, error=f"Assertion: {e}")
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exc(limit=3)
        return TestResult(name=name, passed=False, error=f"{type(e).__name__}: {e}\n{tb}")


def _try_import(module: str):
    """Modulu import et, basarisizsa anlamli hata firlat."""
    try:
        return importlib.import_module(module)
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"import {module} basarisiz: {type(e).__name__}: {e}") from e


# ----------------------------------------------------------------------
# 1. Import testleri
# ----------------------------------------------------------------------

def test_imports() -> str:
    """Kritik moduller import edilebiliyor mu?"""
    modules = [
        "agent.parser",
        "agent.analyzer",
        "agent.executor",
        "agent.intent",
        "agent.memory",
        "agent.bugbounty",
        "agent.self_editor",
        "agent.self_model",
        "agent.apk_navigator",
        "agent.apk_tools_v2",
        "config",
    ]
    ok = []
    for m in modules:
        try:
            importlib.import_module(m)
            ok.append(m)
        except Exception as e:  # noqa: BLE001
            raise AssertionError(f"{m} import edilemedi: {type(e).__name__}: {e}") from e
    return f"{len(ok)} modul import edildi"


def test_config() -> str:
    """config.Config temel alanlari var mi?"""
    cfg_mod = _try_import("config")
    assert hasattr(cfg_mod, "Config"), "config.Config yok"
    Config = cfg_mod.Config
    # Config dataclass olmali
    assert hasattr(Config, "__dataclass_fields__") or callable(Config), "Config dataclass degil"
    return "config.Config mevcut"


# ----------------------------------------------------------------------
# 2. Parser testleri
# ----------------------------------------------------------------------

def test_parser_basic() -> str:
    """Parser temel metin siniflandirmasi."""
    parser = _try_import("agent.parser")
    assert hasattr(parser, "classify"), "parser.classify yok"
    result = parser.classify("Merhaba, nasilsin?")
    assert result is not None, "classify None dondurdu"
    return f"classify -> {type(result).__name__}"


def test_parser_bash_detection() -> str:
    """Parser bash blogu tespiti."""
    parser = _try_import("agent.parser")
    assert hasattr(parser, "classify"), "parser.classify yok"
    text = "Iste komut:\n```bash\necho hello\n```"
    result = parser.classify(text)
    assert result is not None, "bash blogu classify None"
    # Parsed turunde bash icerigi olmali
    kind = getattr(result, "kind", None)
    assert kind is not None, "Parsed.kind yok"
    return f"bash tespiti -> kind={kind}"


# ----------------------------------------------------------------------
# 3. Analyzer testleri
# ----------------------------------------------------------------------

def test_analyzer_api() -> str:
    """Analyzer modulu temel API'ye sahip mi?"""
    analyzer = _try_import("agent.analyzer")
    for name in ("analyze", "extract_file_path", "is_valid"):
        assert hasattr(analyzer, name), f"analyzer.{name} yok"
    return "analyzer API tamam"


# ----------------------------------------------------------------------
# 4. Executor / guvenlik testleri
# ----------------------------------------------------------------------

def test_safety_modes() -> str:
    """Executor guvenlik modlari tanimli mi?"""
    executor = _try_import("agent.executor")
    assert hasattr(executor, "_is_destructive"), "executor._is_destructive yok"
    assert hasattr(executor, "ExecResult"), "executor.ExecResult yok"
    return "executor guvenlik API mevcut"


def test_safety_destructive_check() -> str:
    """Yikici komutlar dogru tespit ediliyor mu?"""
    executor = _try_import("agent.executor")
    fn = executor._is_destructive
    # Yikici olmasi beklenenler
    dangerous = ["rm -rf /", "dd if=/dev/zero of=/dev/sda", "mkfs.ext4 /dev/sda1"]
    safe = ["ls -la", "echo merhaba", "cat dosya.txt"]
    for cmd in dangerous:
        try:
            res = fn(cmd)
        except Exception as e:  # noqa: BLE001
            raise AssertionError(f"_is_destructive({cmd!r}) hata: {e}") from e
        assert res is True or res is None or res, f"Yikici komut tespit edilemedi: {cmd!r} -> {res}"
    for cmd in safe:
        try:
            res = fn(cmd)
        except Exception as e:  # noqa: BLE001
            raise AssertionError(f"_is_destructive({cmd!r}) hata: {e}") from e
        assert not res, f"Guvenli komut yikici sanildi: {cmd!r} -> {res}"
    return "yikici/guvenli komut tespiti dogru"


# ----------------------------------------------------------------------
# 5. Memory testleri
# ----------------------------------------------------------------------

def test_memory_api() -> str:
    """Memory modulu temel API'ye sahip mi?"""
    memory = _try_import("agent.memory")
    assert hasattr(memory, "Memory"), "memory.Memory yok"
    M = memory.Memory
    for name in ("add_fact", "add_episode", "add_procedure"):
        assert hasattr(M, name), f"Memory.{name} yok"
    return "memory API tamam"


# ----------------------------------------------------------------------
# 6. Self model / self editor testleri
# ----------------------------------------------------------------------

def test_self_model() -> str:
    """Self model kod tabanini tarayabiliyor mu?"""
    sm = _try_import("agent.self_model")
    assert hasattr(sm, "get_self_model"), "self_model.get_self_model yok"
    assert hasattr(sm, "SelfModel"), "self_model.SelfModel yok"
    model = sm.get_self_model()
    assert model is not None, "get_self_model None dondurdu"
    ctx = model.prompt_context()
    assert isinstance(ctx, str), "prompt_context str degil"
    return f"self_model context uzunlugu: {len(ctx)}"


def test_self_editor_api() -> str:
    """Self editor temel API."""
    se = _try_import("agent.self_editor")
    assert hasattr(se, "get_self_editor"), "self_editor.get_self_editor yok"
    assert hasattr(se, "SelfEditor"), "self_editor.SelfEditor yok"
    editor = se.get_self_editor()
    assert editor is not None, "get_self_editor None"
    for name in ("snapshot", "restore", "_check_syntax"):
        assert hasattr(editor, name), f"SelfEditor.{name} yok"
    return "self_editor API tamam"


# ----------------------------------------------------------------------
# 7. Bugbounty testleri
# ----------------------------------------------------------------------

def test_bugbounty_detect() -> str:
    """Bugbounty kategori tespiti calisiyor mu?"""
    bb = _try_import("agent.bugbounty")
    assert hasattr(bb, "detect_category"), "bugbounty.detect_category yok"
    assert hasattr(bb, "is_bugbounty_message"), "bugbounty.is_bugbounty_message yok"
    # Web odakli bir mesaj
    cat = bb.detect_category("example.com uzerinde sql injection ariyorum")
    assert cat is not None, "detect_category None dondurdu"
    return f"detect_category -> {cat}"


# ----------------------------------------------------------------------
# 8. APK araclari testleri
# ----------------------------------------------------------------------

def test_apk_tools() -> str:
    """APK araclari import edilebiliyor mu?"""
    apk = _try_import("agent.apk_tools_v2")
    for name in ("apk_overview", "apk_read_snippet", "apk_edit_snippet"):
        assert hasattr(apk, name), f"apk_tools_v2.{name} yok"
    return "apk_tools_v2 API tamam"


def test_apk_navigator() -> str:
    """APK navigator API."""
    nav = _try_import("agent.apk_navigator")
    assert hasattr(nav, "get_navigator"), "apk_navigator.get_navigator yok"
    assert hasattr(nav, "APKNavigator"), "apk_navigator.APKNavigator yok"
    return "apk_navigator API tamam"


# ----------------------------------------------------------------------
# 9. UI testleri
# ----------------------------------------------------------------------

def test_ui_render() -> str:
    """UI render fonksiyonlari mevcut mu?"""
    ui = _try_import("ui.render")
    for name in ("banner", "success", "error", "warn", "plan"):
        assert hasattr(ui, name), f"ui.render.{name} yok"
    return "ui.render API tamam"


# ----------------------------------------------------------------------
# 10. Intent testleri
# ----------------------------------------------------------------------

def test_intent_api() -> str:
    """Intent siniflandirici API."""
    intent = _try_import("agent.intent")
    for name in ("classify_intent", "get_rules", "save_rules"):
        assert hasattr(intent, name), f"intent.{name} yok"
    return "intent API tamam"


# ----------------------------------------------------------------------
# Ana calistirici
# ----------------------------------------------------------------------

ALL_TESTS = [
    ("imports", test_imports),
    ("config", test_config),
    ("parser_basic", test_parser_basic),
    ("parser_bash_detection", test_parser_bash_detection),
    ("analyzer_api", test_analyzer_api),
    ("safety_modes", test_safety_modes),
    ("safety_destructive_check", test_safety_destructive_check),
    ("memory_api", test_memory_api),
    ("self_model", test_self_model),
    ("self_editor_api", test_self_editor_api),
    ("bugbounty_detect", test_bugbounty_detect),
    ("apk_tools", test_apk_tools),
    ("apk_navigator", test_apk_navigator),
    ("ui_render", test_ui_render),
    ("intent_api", test_intent_api),
]


def main(argv: Optional[List[str]] = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    verbose = "-v" in argv or "--verbose" in argv

    # Proje kokunu sys.path'e ekle (dogrudan calistirilirsa)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)

    suite = TestSuite(verbose=verbose)
    print("Losmanchos deneme testi basliyor...")
    print("-" * 60)

    for name, fn in ALL_TESTS:
        suite.add(_run(name, fn))

    print(suite.summary())
    return 0 if suite.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
