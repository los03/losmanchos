"""Evrim döngüsü adım işleyicileri (_evo_read_range/_evo_self_read/_evo_tool) kilidi."""
import json

import pytest

from agent.loop_evolution import EvolutionMixin


class _L(EvolutionMixin):
    def __init__(self):
        self.infos = []

    def on_info(self, m, *a, **k):
        self.infos.append(str(m))


# ---------- READ_RANGE ----------
def test_read_range_basarili(monkeypatch):
    import agent.self_tools as st
    monkeypatch.setattr(st, "read_range", lambda p, s, e: f"ICERIK {p} {s}-{e}")
    h = []
    _L()._evo_read_range(json.dumps({"path": "a.py", "start": 3, "end": 9}), h)
    assert h == ["READ_RANGE a.py [3:9]:\n```\nICERIK a.py 3-9\n```"]


def test_read_range_varsayilan_bitis_ve_kesme(monkeypatch):
    import agent.self_tools as st
    monkeypatch.setattr(st, "read_range", lambda p, s, e: "x" * 5000 + f"|{s}|{e}")
    h = []
    _L()._evo_read_range(json.dumps({"path": "b.py", "start": 10}), h)
    assert "[10:60]" in h[0]                 # end = start + 50
    assert len(h[0]) < 3200                  # içerik 3000'e kesilir


def test_read_range_bozuk_json_hata_satiri():
    h = []
    _L()._evo_read_range("{bozuk", h)
    assert len(h) == 1 and h[0].startswith("read_range HATA:")


# ---------- SELF_READ ----------
def _patch_read(monkeypatch, text="KOD"):
    import agent.self_tools as st
    monkeypatch.setattr(st, "self_read_file", lambda p, max_lines=500: text)


def test_self_read_ilk_okuma_uyarisiz(monkeypatch):
    _patch_read(monkeypatch)
    h, rc = [], {}
    bp, stop = _L()._evo_self_read("x.py", h, rc, "BASE")
    assert stop is None and bp == "BASE" and rc == {"x.py": 1}
    assert h == ["OKUNAN DOSYA: x.py\n```\nKOD\n```"]


def test_self_read_ikinci_okumada_edit_zorlanir(monkeypatch):
    _patch_read(monkeypatch)
    h, rc = [], {"x.py": 1}
    bp, stop = _L()._evo_self_read("x.py", h, rc, "BASE")
    assert stop is None and rc["x.py"] == 2
    assert len(h) == 2 and h[1].startswith("UYARI: x.py zaten 2 kez okundu")
    assert bp.startswith("BASE\n\n## UYARI\n") and "<self_edit>" in bp


def test_self_read_ucuncu_istekte_durdurur(monkeypatch):
    _patch_read(monkeypatch)
    h, rc = [], {"x.py": 2}
    bp, stop = _L()._evo_self_read("x.py", h, rc, "BASE")
    assert stop and "cok kez okundu" in stop and "x.py" in stop
    assert h == [] and bp == "BASE" and rc == {"x.py": 2}   # hiçbir şey değişmez


# ---------- TOOL ----------
class _Reg:
    def __init__(self, tools):
        self.tools, self.calls = tools, []

    def list_tools(self):
        return [{"name": n} for n in self.tools]

    def call(self, name, **kw):
        self.calls.append((name, kw))
        return "SONUC" * 600


def _patch_tool(monkeypatch, tools, parsed):
    import tools.registry as tr
    import agent.loop_evolution as le
    reg = _Reg(tools)
    monkeypatch.setattr(tr, "get_registry", lambda: reg)
    monkeypatch.setattr(le, "parse_tool_call", lambda c: parsed)
    return reg


def test_tool_bilinen_arac_cagrilir_ve_kesilir(monkeypatch):
    reg = _patch_tool(monkeypatch, ["grep"], {"name": "grep", "kwargs": {"q": "x"}})
    h = []
    _L()._evo_tool("...", h)
    assert reg.calls == [("grep", {"q": "x"})]
    assert h[0].startswith("ARAC: grep\n") and len(h[0]) <= len("ARAC: grep\n") + 2000


def test_tool_bilinmeyen_arac_hata_satiri(monkeypatch):
    reg = _patch_tool(monkeypatch, ["grep"], {"name": "yok"})
    h = []
    _L()._evo_tool("...", h)
    assert reg.calls == [] and h[0].startswith("HATA: Bilinmeyen araç: yok")


def test_tool_ayristirilamazsa_sessiz(monkeypatch):
    _patch_tool(monkeypatch, ["grep"], None)
    h = []
    _L()._evo_tool("...", h)
    assert h == []


def test_tool_istisna_hata_satiri(monkeypatch):
    import agent.loop_evolution as le

    def boom(c):
        raise RuntimeError("patladi")
    monkeypatch.setattr(le, "parse_tool_call", boom)
    h = []
    _L()._evo_tool("...", h)
    assert h == ["HATA: Araç çağrısı: patladi"]
