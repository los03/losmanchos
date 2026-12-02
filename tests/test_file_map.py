"""file_map birim testleri: büyük dosyalar için AST haritası + find_in_file.

LLM tüm dosyayı okumak yerine haritadan ilgili satır aralığını seçer; yanlış
harita yanlış yere yönlendirir."""
from agent import file_map as FM

SRC = (
    '"""modül dokümanı."""\n'
    "import os\n"
    "from pathlib import Path\n\n"
    "class Motor:\n"
    "    def calis(self):\n"
    "        return 1\n\n"
    "def yardim(x):\n"
    "    return x\n"
)


def test_file_map_yapisi(tmp_path):
    f = tmp_path / "m.py"
    f.write_text(SRC, encoding="utf-8")
    out = FM.file_map(str(f))
    assert "HARITA: m.py" in out
    assert "import os" in out and "from pathlib import Path" in out
    assert "Motor" in out and "Motor.calis" in out and "yardim" in out
    assert "satir" in out.lower()      # satır aralıkları


def test_file_map_yok_dosya(tmp_path):
    assert "dosya yok" in FM.file_map(str(tmp_path / "yok.py"))


def test_file_map_syntax_hatasi(tmp_path):
    f = tmp_path / "bozuk.py"
    f.write_text("def f(:\n  bozuk\n", encoding="utf-8")
    assert "syntax hatasi" in FM.file_map(str(f))


def test_file_map_max_functions(tmp_path):
    body = "".join(f"def f{i}():\n    return {i}\n\n" for i in range(60))
    f = tmp_path / "cok.py"
    f.write_text(body, encoding="utf-8")
    out = FM.file_map(str(f), max_functions=10)
    assert "fonksiyon daha" in out     # kırpma notu


def test_find_in_file(tmp_path):
    f = tmp_path / "m.py"
    f.write_text(SRC, encoding="utf-8")
    out = FM.find_in_file(str(f), "def yardim")
    assert "1 sonuc" in out and "def yardim" in out
    assert "bulunamadi" in FM.find_in_file(str(f), "yoksuzkelime")
    assert "dosya yok" in FM.find_in_file(str(tmp_path / "yok.py"), "x")
