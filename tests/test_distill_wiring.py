"""loop.py damıtma etiketlemesi bağlı mı? (begin/good/end yolları)."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOOP = (ROOT / "agent" / "loop.py").read_text(encoding="utf-8")


def test_distill_helpers_defined():
    assert "def _distill_begin" in LOOP
    assert "def _distill_good" in LOOP
    assert "def _distill_end" in LOOP


def test_distill_begin_in_run_task():
    # _run_task gövdesinde begin çağrısı olmalı
    idx = LOOP.index("def _run_task")
    body = LOOP[idx:idx + 800]
    assert "_distill_begin" in body


def test_distill_good_on_success_paths():
    # En az iki success yolunda mark_good benzeri çağrı
    assert LOOP.count("_distill_good()") >= 3
    assert LOOP.count("_distill_end") >= 4


def test_syntax():
    ast.parse(LOOP)
