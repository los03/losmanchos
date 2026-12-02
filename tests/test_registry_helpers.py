"""P3: araç olmayan yardımcı modüller (net/distill/meter) LLM araç listesinde olmamalı."""
import json

import tools.registry as R
from tools.registry import ToolRegistry, NON_TOOL_MODULES


def test_yardimci_moduller_listede_yok():
    reg = ToolRegistry()
    files = {t["file"] for t in reg.list_tools()}
    assert not (files & NON_TOOL_MODULES)
    names = {t["name"] for t in reg.list_tools()}
    assert not ({"is_online", "wait_online", "redact", "aggregate"} & names)


def test_yardimci_moduller_hala_import_edilebilir():
    from tools import net, distill, meter
    assert callable(net.is_online) and callable(distill.redact) and callable(meter.aggregate)


def test_eski_indeksteki_yardimci_kayitlari_atilir(tmp_path, monkeypatch):
    idx = tmp_path / "tools_index.json"
    idx.write_text(json.dumps({
        "is_online": {"name": "is_online", "doc": "x", "file": "net.py", "loaded": True},
        "gercek": {"name": "gercek", "doc": "y", "file": "baska.py", "loaded": True},
    }))
    monkeypatch.setattr(R, "TOOLS_INDEX", idx)
    monkeypatch.setattr(R, "TOOLS_DIR", tmp_path / "yok")  # autoload bos
    reg = ToolRegistry()
    assert "is_online" not in reg.tools and "gercek" in reg.tools
