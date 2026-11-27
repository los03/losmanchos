"""_run_evolution ilk turda LLM'e giden istemin BİREBİR kilidi (altın dosya).

Altın dosya refaktör öncesi kodla üretildi. İstem bilerek değiştirilirse:
    UPDATE_GOLDEN=1 python -m pytest tests/test_evo_prompt_golden.py
"""
import os
from pathlib import Path

import pytest

GOLD = Path(__file__).parent / "golden" / "evo_prompt.txt"


class _SM:
    def scan(self):
        return ["a.py", "b.py"]


def _first_prompt(monkeypatch, **ctx):
    from agent.loop_evolution import EvolutionMixin
    import agent.self_model as SMod

    class L(EvolutionMixin):
        def __init__(self):
            self.prompts = []

        def on_info(self, *a, **k):
            pass

        def _evo_gather(self, msg):
            return (ctx.get("context", "KOD-OZETI"), ctx.get("mem", "GECMIS"), ctx.get("git", "GIT-RAPORU"),
                    ctx.get("graph", "KOD-GRAFI"), ctx.get("web", ""), ctx.get("exp", ""))

        def _ask(self, prompt, task_type="chat"):
            self.prompts.append(prompt)
            raise RuntimeError("dur")      # ilk istemi al, döngüyü bitir
    monkeypatch.setattr(SMod, "get_self_model", lambda: _SM())
    l = L()
    out = l._run_evolution(ctx.get("msg", "kendini gelistir"))
    assert out == "❌ LLM hatasi: dur"
    return l.prompts[0]


def test_ilk_istem_birebir(monkeypatch):
    got = _first_prompt(monkeypatch)
    if os.environ.get("UPDATE_GOLDEN") or not GOLD.exists():
        GOLD.write_text(got, encoding="utf-8")
    assert got == GOLD.read_text(encoding="utf-8")


def test_web_ve_uzman_bloklari_kosullu(monkeypatch):
    bos = _first_prompt(monkeypatch)
    dolu = _first_prompt(monkeypatch, web="WEB-SONUC", exp="UZMAN-BLOK")
    assert "## INTERNET ARAMASI\nWEB-SONUC\n\n" in dolu and "UZMAN-BLOK\n\n" in dolu
    assert "## INTERNET ARAMASI" not in bos


def test_dispatch_eslemesi():
    from agent.loop_evolution import EvolutionMixin
    from agent.parser import Kind
    import types
    seen = []

    class L(EvolutionMixin):
        def _evo_read_range(self, c, h): seen.append(("rr", c))
        def _evo_self_read(self, c, h, rc, bp): return (bp + "+", seen.append(("sr", c)) or "")
        def _evo_tool(self, c, h): seen.append(("tool", c))
        def _evo_self_edit(self, c, h): return "BITTI" if c == "x" else None
        def _evo_done(self, raw, um, st, mx, rc, h): return None

    P = lambda k, c: types.SimpleNamespace(kind=k, content=c)
    l, h = L(), []
    d = lambda p: l._evo_dispatch(p, "raw", "msg", 1, 5, {}, h, "BP")
    assert d(P(Kind.READ_RANGE, "a")) == ("BP", None)
    assert d(P(Kind.SELF_READ, " f ")) == ("BP+", None)      # stop '' -> devam
    assert d(P(Kind.TOOL, "t")) == ("BP", None)
    assert d(P(Kind.SELF_EDIT, "x")) == ("BP", "BITTI")
    assert d(P(Kind.SELF_EDIT, "y")) == ("BP", None)
    assert d(P(Kind.DONE, "")) == ("BP", None)
    assert d(P(Kind.CHAT, "merhaba")) == ("BP", None)
    assert h == ["ONCEKI CEVAP (chat): merhaba"]
    assert seen == [("rr", "a"), ("sr", "f"), ("tool", "t")]
