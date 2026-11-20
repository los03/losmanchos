"""tools/test_deneme.py — Losmanchos deneme/duman testi.

Kullanım:
    python -m tools.test_deneme
    python tools/test_deneme.py

Amaç: Temel modüllerin içe aktarılabildiğini, kritik sınıf/fonksiyonların
mevcut olduğunu ve basit davranışların beklendiği gibi çalıştığını hızlıca
doğrulamak. Ağır bağımlılık yok, LLM çağrısı yok, dosya yazımı yok.
"""

from __future__ import annotations

import importlib
import sys
import traceback
from typing import Callable, List, Tuple


class TestResult:
    def __init__(self, name: str, ok: bool, detail: str = "") -> None:
        self.name = name
        self.ok = ok
        self.detail = detail

    def __repr__(self) -> str:  # pragma: no cover - sadece debug
        state = "OK" if self.ok else "FAIL"
        return f"<TestResult {self.name} {state} {self.detail!r}>"


RESULTS: List[TestResult] = []


def _run(name: str, fn: Callable[[], None]) -> None:
    try:
        fn()
        RESULTS.append(TestResult(name, True))
        print(f"[OK]   {name}")
    except Exception as exc:  # noqa: BLE001 - testte her şeyi yakala
        RESULTS.append(TestResult(name, False, str(exc)))
        print(f"[FAIL] {name}: {exc}")
        traceback.print_exc()


# ---------------------------------------------------------------------------
# Modül içe aktarma testleri
# ---------------------------------------------------------------------------

_MODULES_TO_IMPORT = [
    "config",
    "agent.parser",
    "agent.memory",
    "agent.self_model",
    "agent.self_tools",
    "agent.safety",
    "agent.intent",
    "agent.analyzer",
    "agent.self_editor",
]


def test_imports() -> None:
    for mod_name in _MODULES_TO_IMPORT:
        importlib.import_module(mod_name)


# ---------------------------------------------------------------------------
# Parser testleri
# ---------------------------------------------------------------------------


def test_parser_basic() -> None:
    from agent import parser as p

    # Sınıf ve enum var mı?
    assert hasattr(p, "Kind"), "parser.Kind yok"
    assert hasattr(p, "Parsed"), "parser.Parsed yok"
    assert hasattr(p, "classify"), "parser.classify yok"

    # Bash bloğu tespiti doğrudan Kind üzerinden mi, sınıflandırıcı üzerinden mi
    # bilinmiyor; en azından classify bir Parsed döndürmeli.
    parsed = p.classify("merhaba")
    assert isinstance(parsed, p.Parsed), f"classify Parsed döndürmedi: {type(parsed)!r}"


def test_parser_bash_detection() -> None:
    from agent import parser as p

    text_with_bash = "Bir komut:\n```bash\necho merhaba\n```\n"
    assert p._has_bash_block(text_with_bash) is True

    text_without = "Sadece düz metin."
    assert p._has_bash_block(text_without) is False


# ---------------------------------------------------------------------------
# Safety testleri
# ---------------------------------------------------------------------------


def test_safety_modes() -> None:
    from agent import safety

    original = safety.is_evolution_mode()
    try:
        safety.set_evolution_mode(True)
        assert safety.is_evolution_mode() is True
        safety.set_evolution_mode(False)
        assert safety.is_evolution_mode() is False
    finally:
        safety.set_evolution_mode(original)


def test_safety_destructive_check() -> None:
    from agent import safety

    # check fonksiyonu bir karar/izin nesnesi döndürüyor olmalı; en azından
    # zararsız bir komut için hata fırlatmamalı.
    verdict = safety.check("ls -la")
    assert verdict is not None, "safety.check None döndü"


# ---------------------------------------------------------------------------
# Memory testleri
# ---------------------------------------------------------------------------


def test_memory_roundtrip() -> None:
    from agent.memory import Memory

    mem = Memory()
    assert hasattr(mem, "add_fact")
    assert hasattr(mem, "add_episode")
    assert hasattr(mem, "add_procedure")

    # Aynı süreç içinde ekleyip okuyabiliyor muyuz?
    mem.add_fact("test_fact_key", "test_fact_value")
    # Memory yapısı serbest; en azından hata fırlatmamalı.


# ---------------------------------------------------------------------------
# Self model testleri
# ---------------------------------------------------------------------------


def test_self_model_scan() -> None:
    from agent.self_model import get_self_model

    sm = get_self_model()
    assert sm is not None
    # prompt_context string döndürmeli
    ctx = sm.prompt_context()
    assert isinstance(ctx, str), f"prompt_context str değil: {type(ctx)!r}"


# ---------------------------------------------------------------------------
# Config testleri
# ---------------------------------------------------------------------------


def test_config_exists() -> None:
    import config as cfg
    assert hasattr(cfg, "Config")
    # get_token çağrısı token yoksa hata verebilir; sadece varlığını kontrol et.
    assert hasattr(cfg.Config, "get_token") or hasattr(cfg, "get_token")


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

_TESTS: List[Tuple[str, Callable[[], None]]] = [
    ("imports", test_imports),
    ("parser.basic", test_parser_basic),
    ("parser.bash_detection", test_parser_bash_detection),
    ("safety.modes", test_safety_modes),
    ("safety.destructive_check", test_safety_destructive_check),
    ("memory.roundtrip", test_memory_roundtrip),
    ("self_model.scan", test_self_model_scan),
    ("config.exists", test_config_exists),
]


def main() -> int:
    print("=" * 60)
    print("Losmanchos — deneme testleri")
    print("=" * 60)
    for name, fn in _TESTS:
        _run(name, fn)

    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r.ok)
    failed = total - passed
    print("-" * 60)
    print(f"Toplam: {total}  Başarılı: {passed}  Başarısız: {failed}")
    print("=" * 60)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
