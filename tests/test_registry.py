from tools.registry import get_registry


def test_registry_load():
    reg = get_registry()
    assert isinstance(reg.list_tools(), list)


def test_call_name_parametreli_arac_cakismaz(tmp_path, monkeypatch):
    """registry.call, 'name' kwarg'lı araçla çakışmamalı (load_skill/save_skill bug'ı)."""
    from tools.registry import ToolRegistry
    import tools.registry as R
    f = tmp_path / "zz_tool.py"
    f.write_text("def echo_name(name):\n    '''isim yazar'''\n    return 'ad=' + name\n")
    reg = ToolRegistry.__new__(ToolRegistry)
    reg.tools = {}
    reg._load_file(f)
    monkeypatch.setattr(R, "TOOLS_DIR", tmp_path)
    assert reg.call("echo_name", name="deneme") == "ad=deneme"   # çakışma yok
