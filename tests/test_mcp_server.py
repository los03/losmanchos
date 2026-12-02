"""agent/mcp_server.py: elle JSON-RPC protokolü + güvenlik (registry araçları varsayılan KAPALI) + stdio döngüsü."""
import io
import json

import pytest

from agent import mcp_server as M


def _call(method, params=None, mid=1):
    return M.handle({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


def test_gecersiz_istek_ve_bildirim():
    assert M.handle("x")["error"]["code"] == -32600
    assert M.handle({"jsonrpc": "1.0", "id": 1, "method": "ping"})["error"]["code"] == -32600
    assert M.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None     # id yok = bildirim, yanıt yok


def test_initialize_surum_pazarligi_ve_ping():
    r = _call("initialize", {"protocolVersion": "2024-11-05"})["result"]
    assert r["protocolVersion"] == "2024-11-05" and r["serverInfo"]["name"] == "losmanchos"
    assert _call("initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"] == M.PROTO   # bilinmeyen → varsayılan
    assert _call("ping")["result"] == {}
    assert _call("yok/yontem")["error"]["code"] == -32601


def test_tools_list_yalniz_yerlesik_varsayilan(monkeypatch):
    monkeypatch.delenv("LOS_MCP_TOOLS", raising=False)
    names = [t["name"] for t in _call("tools/list")["result"]["tools"]]
    assert set(names) == set(M.BUILTIN) and {"gorev_ekle", "pano_durumu", "ajan_durumu", "arac_listesi"} <= set(names)
    for t in _call("tools/list")["result"]["tools"]:
        assert t["inputSchema"]["type"] == "object"


def test_registry_araci_izinsiz_kapali_isError(monkeypatch):
    monkeypatch.delenv("LOS_MCP_TOOLS", raising=False)
    with pytest.raises(PermissionError):
        M.call_tool("herhangi_arac", {})
    r = _call("tools/call", {"name": "herhangi_arac", "arguments": {}})["result"]
    assert r["isError"] is True and "kapalı" in r["content"][0]["text"]          # protokol hatası değil, araç hatası


def test_izin_listesi_ayristirma(monkeypatch):
    monkeypatch.setenv("LOS_MCP_TOOLS", " a , b ,, ")
    assert M._allowed_registry() == {"a", "b"}
    monkeypatch.setenv("LOS_MCP_TOOLS", "*")
    assert M._allowed_registry() == {"*"}
    monkeypatch.setenv("LOS_MCP_TOOLS", "")
    assert M._allowed_registry() == set()


def test_izinli_ama_olmayan_arac_keyerror(monkeypatch):
    monkeypatch.setenv("LOS_MCP_TOOLS", "*")
    monkeypatch.setattr(M, "_registry_fn", lambda name: None)
    with pytest.raises(KeyError):
        M.call_tool("yok_boyle_arac", {})


def test_cikti_siniri_ve_args_dict_degilse_bos(monkeypatch):
    monkeypatch.setitem(M.BUILTIN, "uzun", ("d", M._obj(), lambda: "x" * (M.MAX_OUT * 2)))
    assert len(M.call_tool("uzun", None)) == M.MAX_OUT
    monkeypatch.setitem(M.BUILTIN, "tek", ("d", M._obj(), lambda: "ok"))
    assert M.call_tool("tek", ["liste", "args"]) == "ok"                           # dict değilse {} sayılır, çökmez


def test_schema_of_tipler_ve_zorunlu_alanlar():
    def f(a, b: int, c: float = 1.0, d: bool = False, *args, **kw):
        return None
    s = M._schema_of(f)
    assert s["properties"] == {"a": {"type": "string"}, "b": {"type": "integer"},
                               "c": {"type": "number"}, "d": {"type": "boolean"}}
    assert s["required"] == ["a", "b"]                                              # varsayılanlılar zorunlu değil


def test_serve_stdio_bozuk_json_bos_satir_ve_bildirim():
    girdi = "\n".join([
        "bu json degil",
        "",
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}),
    ]) + "\n"
    out = io.StringIO()
    M.serve_stdio(io.StringIO(girdi), out)
    rows = [json.loads(x) for x in out.getvalue().splitlines()]
    assert [r.get("id") for r in rows] == [None, 7]                                 # parse hatası + ping; bildirim yanıtsız
    assert rows[0]["error"]["code"] == -32700 and rows[1]["result"] == {}
