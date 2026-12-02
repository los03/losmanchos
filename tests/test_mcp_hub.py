import json
import sys

import pytest

from agent import mcp_hub
from agent.mcp_client import McpClient


def test_suggest():
    assert mcp_hub.suggest("github repo issue aç")[0]["name"] == "github"
    assert mcp_hub.suggest("panoya görev ekle")[0]["name"] == "losmanchos"
    assert mcp_hub.suggest("zzz qqq") == []


def test_ensure():
    assert "npm" in mcp_hub.ensure("github")
    assert "gerekmez" in mcp_hub.ensure("losmanchos")
    with pytest.raises(KeyError):
        mcp_hub.ensure("yok")


def test_create_server_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(mcp_hub, "SERVERS_DIR", tmp_path)
    monkeypatch.setattr(mcp_hub, "ROOT", tmp_path)
    rel = mcp_hub.create_server("deneme", "test sunucusu")
    assert rel.endswith("deneme.py")
    assert "deneme" in json.loads((tmp_path / "mcp.json").read_text())["servers"]
    c = McpClient("deneme", sys.executable, [str(tmp_path / "deneme.py")])
    try:
        assert c.list_tools()[0]["name"] == "deneme_ornek"
        assert c.call_tool("deneme_ornek", {"girdi": "x"}) == "ornek: x"
    finally:
        c.stop()
    with pytest.raises(FileExistsError):
        mcp_hub.create_server("deneme")
    for bad in ("../x", "A", "a b", ""):
        with pytest.raises(ValueError):
            mcp_hub.create_server(bad)
