"""tools/file_map_tool.py + tools/code_tools.py: gerçek dosyada entegrasyon (sahte değil)."""
from tools import code_tools, file_map_tool

_SRC = '''"""başlık."""
import os


def foo(x):
    return x + 1


class Bar:
    def m(self):
        return 2
'''


def _py(tmp_path):
    p = tmp_path / "ornek.py"
    p.write_text(_SRC, encoding="utf-8")
    return str(p)


def test_file_map_yapiyi_cikarir(tmp_path):
    out = file_map_tool.file_map(_py(tmp_path))
    assert "foo" in out and "Bar" in out                   # fonksiyon + sınıf haritada


def test_find_in_file_satir_dondurur(tmp_path):
    out = file_map_tool.find_in_file(_py(tmp_path), "def foo")
    assert "foo" in out and any(c.isdigit() for c in out)  # satır numarasıyla


def test_read_range_sadece_araligi(tmp_path):
    out = code_tools.read_range(_py(tmp_path), 1, 2)
    assert "başlık" in out and "return x + 1" not in out    # yalnız [1,2]


def test_grep_symbol_tanimi_bulur(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _py(tmp_path)
    out = code_tools.grep_symbol("foo")
    assert "foo" in out
