import json
import sys
import textwrap

import pytest

from agent.mcp_client import McpClient, McpError, McpManager, load_config

FAKE = textwrap.dedent('''
    import json, sys, time
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m:
            continue
        meth, rid = m["method"], m["id"]
        if meth == "initialize":
            r = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "fake"}}
        elif meth == "tools/list":
            r = {"tools": [{"name": "echo", "description": "yankı"}, {"name": "gizli", "description": "x"}]}
        elif meth == "tools/call":
            n = m["params"]["name"]
            if n == "yavas":
                time.sleep(5)
            if n == "hata":
                r = {"content": [{"type": "text", "text": "kötü"}], "isError": True}
            else:
                r = {"content": [{"type": "text", "text": "yankı:" + json.dumps(m["params"]["arguments"])}]}
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": rid, "error": {"message": "yok"}}), flush=True)
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": r}), flush=True)
''')


@pytest.fixture
def fake(tmp_path):
    p = tmp_path / "fake.py"
    p.write_text(FAKE)
    return str(p)


def test_list_and_call(fake):
    c = McpClient("f", sys.executable, [fake])
    try:
        assert {t["name"] for t in c.list_tools()} == {"echo", "gizli"}
        assert c.call_tool("echo", {"a": 1}) == 'yankı:{"a": 1}'
    finally:
        c.stop()


def test_allow_list(fake):
    c = McpClient("f", sys.executable, [fake], allow=["echo"])
    try:
        assert [t["name"] for t in c.list_tools()] == ["echo"]
        with pytest.raises(McpError):
            c.call_tool("gizli")
    finally:
        c.stop()


def test_is_error_and_timeout(fake):
    c = McpClient("f", sys.executable, [fake], timeout=1)
    try:
        with pytest.raises(McpError):
            c.call_tool("hata")
        with pytest.raises(McpError, match="zaman aşımı"):
            c.call_tool("yavas")
    finally:
        c.stop()


def test_bad_command():
    with pytest.raises(McpError):
        McpClient("x", "/yok/boyle/komut").start()


def test_manager_and_config(fake, tmp_path):
    cfg = tmp_path / "mcp.json"
    cfg.write_text(json.dumps({"servers": {"s": {"command": sys.executable, "args": [fake], "allow": ["echo"]}}}))
    m = McpManager(load_config(cfg))
    try:
        assert [t["name"] for t in m.list_all()] == ["s.echo"]
        assert m.call("s.echo", {}).startswith("yankı:")
        with pytest.raises(McpError):
            m.call("yok.echo")
    finally:
        m.close()
    assert load_config(tmp_path / "olmayan.json") == {}


def test_registry_tools(fake, tmp_path, monkeypatch):
    import agent.mcp_client as mc
    from tools.registry import ToolRegistry
    mgr = McpManager({"s": {"command": sys.executable, "args": [fake], "allow": ["echo"]}})
    monkeypatch.setattr(mc, "_MANAGER", mgr)
    try:
        r = ToolRegistry()
        assert {"mcp_listele", "mcp_cagir", "mcp_oner", "mcp_sunucu_uret"} <= set(r.tools)
        assert "s.echo" in r.call("mcp_listele")
        assert r.call("mcp_cagir", arac="s.echo", argumanlar='{"a": 2}') == 'yankı:{"a": 2}'
        assert r.call("mcp_cagir", arac="yok.x").startswith("MCP hatası")
        assert "github" in r.call("mcp_oner", istek="github issue")
    finally:
        mgr.close()


def test_repo_mcp_json_gecerli():
    from agent.mcp_client import ROOT, load_config
    cfg = load_config(ROOT / "mcp.json")
    assert "losmanchos" in cfg
    assert "gorev_ekle" not in cfg["losmanchos"].get("allow", [])   # yazan araç varsayılan kapalı
