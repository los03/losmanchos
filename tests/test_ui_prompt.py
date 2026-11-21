"""ui/prompt.py: geri dusme, komut listesi esitligi, tamamlama, gecmis kaliciligi, ozet tekrari."""
import re
from pathlib import Path

import pytest

from ui import prompt as P
from tests.test_run_flow import make_loop

BASE = Path(__file__).resolve().parent.parent


def test_falls_back_to_input_when_not_tty(monkeypatch):
    r = P.Reader()                       # pytest'te stdin TTY degil
    assert not r.fancy
    monkeypatch.setattr("builtins.input", lambda p="": "merhaba")
    assert r.read() == "merhaba"


def test_simple_input_env_forces_fallback(monkeypatch):
    monkeypatch.setenv("LOS_SIMPLE_INPUT", "1")
    assert not P.Reader().fancy


def test_eof_propagates_in_fallback(monkeypatch):
    def boom(p=""):
        raise EOFError
    monkeypatch.setattr("builtins.input", boom)
    with pytest.raises(EOFError):
        P.Reader().read()


def test_slash_commands_cover_handler_and_intent():
    src = (BASE / "losmanchos.py").read_text(encoding="utf-8")
    handled = set(re.findall(r'"(/[a-z]+)"', src[src.index("def handle_command"):]))
    assert handled, "handle_command komutlari bulunamadi"
    missing = handled - set(P.SLASH_COMMANDS)
    assert not missing, f"tamamlamada yok: {missing}"
    from agent.intent import _UI_COMMAND_PATTERNS
    for pat in _UI_COMMAND_PATTERNS:
        assert pat.lstrip("^") in P.SLASH_COMMANDS, pat


def test_toolbar_text():
    assert "/help" in P.toolbar_text()
    t = P.toolbar_text("📊 3 LLM cagrisi | ~2000 token (tahmini) | 5s")
    assert "3 LLM cagrisi" in t and "📊" not in t


def _session(tmp_path, text):
    """(reader, kapat) dondurur; pipe input context manager'ini acik tutar."""
    import contextlib
    pytest.importorskip("prompt_toolkit")
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    stack = contextlib.ExitStack()
    inp = stack.enter_context(create_pipe_input())
    inp.send_text(text)
    r = P.Reader.__new__(P.Reader)
    r._toolbar = lambda: "x"
    r._session = r._build(tmp_path / "hist", input=inp, output=DummyOutput())
    return r, stack


def test_fancy_session_reads_and_persists_history(tmp_path):
    r, stack = _session(tmp_path, "selam dunya\r")
    with stack:
        assert r.read() == "selam dunya"
    assert "selam dunya" in (tmp_path / "hist").read_text(encoding="utf-8")


def test_slash_completer_only_for_slash_prefix(tmp_path):
    pytest.importorskip("prompt_toolkit")
    from prompt_toolkit.completion import CompleteEvent
    from prompt_toolkit.document import Document
    r, stack = _session(tmp_path, "")
    with stack:
        comp = r._session.completer
        got = [c.text for c in comp.get_completions(Document("/he"), CompleteEvent())]
        assert got == ["/help"]
        assert list(comp.get_completions(Document("merhaba"), CompleteEvent())) == []
        assert list(comp.get_completions(Document("/help x"), CompleteEvent())) == []


def test_task_summary_not_printed_twice(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\necho hi\n```", "DONE", "OZET"])
    lp._chat_printed = False
    assert lp.run("bir sey yap") == "OZET"
    assert lp._chat_printed is True     # report_box gosterdi -> main tekrar basmaz
