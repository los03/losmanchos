"""agent/self_tools.py: okuma/arama/patch araçları (hakem dosyası: SADECE test, kod değişmedi)."""
import pytest
import config
import agent.self_tools as ST

SRC = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / "agent").mkdir()
    monkeypatch.setattr(ST, "__file__", str(tmp_path / "agent" / "self_tools.py"))
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    return tmp_path


def test_read_range(root):
    (root / "m.py").write_text("".join(f"l{i}\n" for i in range(1, 11)))
    out = ST.read_range("m.py", 3, 5)
    assert "satir 3-5 / 10" in out and "   3| l3" in out and "   5| l5" in out and "l6" not in out
    assert "satir 8-10 / 10" in ST.read_range("m.py", 8, 99)       # sona kırpılır
    assert "satir 1-1" in ST.read_range("m.py", -5, 0)             # alt sınır
    with pytest.raises(FileNotFoundError):
        ST.read_range("yok.py", 1, 2)


def test_grep_symbol(root):
    (root / "a.py").write_text("def hedef():\n    pass\n")
    (root / "b.py").write_text("x = hedef()\ny = hedef_baska()\n")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "c.py").write_text("hedef()\n")
    out = ST.grep_symbol("hedef")
    assert "2 gecis" in out and "a.py:1" in out and "b.py:1" in out
    assert "hedef_baska" not in out and "__pycache__" not in out     # tam kelime, önbellek hariç
    assert "bulunamadi" in ST.grep_symbol("yoksuzsembol")
    assert "1 gecis" in ST.grep_symbol("hedef", max_results=1)


def test_patch_file_degistirir(root):
    (root / "m.py").write_text(SRC)
    out = ST.patch_file("m.py", "return 2", "return 22")
    assert "patch uygulandi" in out
    assert (root / "m.py").read_text() == SRC.replace("return 2", "return 22")


def test_patch_file_hatalar_dosyayi_bozmaz(root):
    (root / "m.py").write_text(SRC)
    with pytest.raises(ValueError, match="bulunamadi"):
        ST.patch_file("m.py", "yok boyle bir sey", "x")
    with pytest.raises(ValueError, match="kez geciyor"):
        ST.patch_file("m.py", "return", "yield")            # 2 kez geçiyor, count=1
    with pytest.raises(ValueError, match="syntax"):
        ST.patch_file("m.py", "return 2", "return (")
    with pytest.raises(FileNotFoundError):
        ST.patch_file("yok.py", "a", "b")
    assert (root / "m.py").read_text() == SRC


def test_patch_file_count_ve_py_olmayan(root):
    (root / "n.txt").write_text("a a a")
    ST.patch_file("n.txt", "a", "b", count=3)
    assert (root / "n.txt").read_text() == "b b b"
    (root / "n.txt").write_text("x ( y")
    ST.patch_file("n.txt", "( y", "((")                       # .py değil: sözdizimi kontrolü yok
    assert (root / "n.txt").read_text() == "x (("


def test_patch_file_hakem_ve_testler_korunur(root):
    (root / "guard.py").write_text(SRC)
    (root / "tests").mkdir()
    (root / "tests" / "test_x.py").write_text(SRC)
    with pytest.raises(PermissionError):
        ST.patch_file("guard.py", "return 2", "return 3")
    with pytest.raises(PermissionError):
        ST.patch_file("tests/test_x.py", "return 2", "return 3")
    with pytest.raises(PermissionError):
        ST.patch_file("agent/../guard.py", "return 2", "return 3")   # yol atlatma çözülür
    assert (root / "guard.py").read_text() == SRC


@pytest.mark.xfail(strict=True, reason="BİLİNEN AÇIK: kök dışı mutlak yol sessizce yamalanabiliyor "
                   "(relative_to ValueError yutuluyor). Hakem dosyası: insan onaylı düzeltme gerek; "
                   "düzelince bu işaret kalkmalı (strict).")
def test_patch_file_kok_disi_yol_reddedilmeli(root, tmp_path_factory):
    outside = tmp_path_factory.mktemp("disari") / "x.txt"
    outside.write_text("gizli")
    with pytest.raises(PermissionError):
        ST.patch_file(str(outside), "gizli", "ELE GECIRILDI")


def test_affected_tests(root):
    (root / "tests").mkdir()
    (root / "tests" / "test_foo.py").write_text("")
    (root / "tests" / "test_foo_extra.py").write_text("")
    out = ST.affected_tests("agent/foo.py")
    assert "tests/test_foo.py" in out and "tests/test_foo_extra.py" in out
    assert "ozel test yok" in ST.affected_tests("agent/baska.py")


def test_self_read_file(root):
    (root / "k.py").write_text("x = 1\ny = 2\n")
    assert ST.self_read_file("k.py") == "x = 1\ny = 2"
    assert "dosya yok" in ST.self_read_file("yok.py")
    (root / "buyuk.py").write_text("".join(f"v{i} = {i}\n" for i in range(600)))
    out = ST.self_read_file("buyuk.py")
    assert "BUYUK DOSYA" in out and "ILK 50 SATIR" in out and "v599" not in out
