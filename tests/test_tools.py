"""tools birim testleri: TOOL çağrısı ayrıştırma + registry köprüsü.

LLM araç çağrılarını 'TOOL: ad({...})' biçiminde yazar; parse_tool_call bunu
güvenli şekilde ayrıştırmalı (iç içe süslü/tırnak, çift-süslü template reddi,
tek-tırnak fallback)."""
from agent import tools as T


def test_parse_basit():
    r = T.parse_tool_call('TOOL: read_file({"path": "a.py"})')
    assert r == {"name": "read_file", "kwargs": {"path": "a.py"}}


def test_parse_tool_yoksa_none():
    assert T.parse_tool_call("burada TOOL yok") is None


def test_parse_ic_ice_suslu_ve_tirnakli_suslu():
    # JSON değeri içinde '{' ve '}' karakterleri (string içinde) doğru atlanmalı
    r = T.parse_tool_call('TOOL: run({"cmd": "echo {x}", "n": 1})')
    assert r["name"] == "run" and r["kwargs"] == {"cmd": "echo {x}", "n": 1}


def test_parse_cift_suslu_template_reddedilir():
    assert T.parse_tool_call('TOOL: f({{template}})') is None


def test_parse_tek_tirnak_fallback():
    r = T.parse_tool_call("TOOL: f({'a': 1})")
    assert r == {"name": "f", "kwargs": {"a": 1}}


def test_parse_bozuk_json_none():
    assert T.parse_tool_call('TOOL: f({bozuk json})') is None


def test_execute_tool_registry_cagirir(monkeypatch):
    class FakeReg:
        def call(self, name, **kw): return f"çalıştı:{name}:{kw}"
    monkeypatch.setattr(T, "get_registry", lambda: FakeReg())
    assert T.execute_tool("x", {"a": 1}) == "çalıştı:x:{'a': 1}"


def test_list_tools_prompt(monkeypatch):
    class FakeReg:
        def list_tools(self): return [{"name": "oku", "doc": "dosya okur"}]
    monkeypatch.setattr(T, "get_registry", lambda: FakeReg())
    assert "oku: dosya okur" in T.list_tools_prompt()


def test_list_tools_prompt_bos(monkeypatch):
    class FakeReg:
        def list_tools(self): return []
    monkeypatch.setattr(T, "get_registry", lambda: FakeReg())
    assert "henüz araç yok" in T.list_tools_prompt()
