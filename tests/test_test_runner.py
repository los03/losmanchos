"""test_runner birim testleri: evrim kapısının STATİK kontrolü (hakem dosyası).

undefined_names, 'tanım silinmiş ama kullanımı kalmış' yamasını yakalar — import
kontrolünün göremediği, ancak çalışınca patlayan NameError'ları. (Gerçekte bu gate
`executor.SANDBOX_FORBIDDEN` silinmesini yakalamak için eklenmişti.) test_runner.py
hakem dosyası; bu dosya yalnız TEST, kodu değiştirmez."""
from pathlib import Path
from agent import test_runner as TR


# ─── undefined_names: statik tanımsız-isim tespiti ───

def test_temiz_kod_bos():
    assert TR.undefined_names("x = 1\nprint(x)\n") == []


def test_tanimsiz_isim_yakalanir():
    bad = TR.undefined_names("print(tanimsiz_isim)\n")
    assert bad == [(1, "tanimsiz_isim")]


def test_import_ve_arg_baglanir():
    assert TR.undefined_names("import os\nos.getcwd()\n") == []
    assert TR.undefined_names("def f(a):\n    return a\n") == []


def test_tanimsiz_isim_fonksiyonda():
    bad = TR.undefined_names("def f(a):\n    return a + eksik\n")
    assert (2, "eksik") in bad


def test_except_nameerror_muaf():
    src = "try:\n    foo_belki_yok()\nexcept NameError:\n    pass\n"
    assert TR.undefined_names(src) == []


def test_import_yildiz_muaf():
    assert TR.undefined_names("from mod import *\nneyse()\n") == []


def test_builtins_baglanir():
    assert TR.undefined_names("print(len([1,2]))\n") == []


# ─── static_check: dosya sarmalayıcı ───

def test_static_check_temiz(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("y = 2\nprint(y)\n", encoding="utf-8")
    ok, msg = TR.static_check(f)
    assert ok is True and msg == "OK"


def test_static_check_tanimsiz(tmp_path):
    f = tmp_path / "b.py"
    f.write_text("print(yok_bu)\n", encoding="utf-8")
    ok, msg = TR.static_check(f)
    assert ok is False and "tanimsiz isim" in msg and "yok_bu" in msg


def test_static_check_syntax(tmp_path):
    f = tmp_path / "c.py"
    f.write_text("def f(:\n  bozuk\n", encoding="utf-8")
    ok, msg = TR.static_check(f)
    assert ok is False and "syntax" in msg


# ─── snapshot / rollback ───

def test_snapshot_rollback(tmp_path):
    f = tmp_path / "m.py"
    f.write_text("orijinal = 1\n", encoding="utf-8")
    snap = TR.snapshot_file(f)
    assert snap and Path(snap).exists()
    f.write_text("degisti = 2\n", encoding="utf-8")
    assert TR.rollback_file(f, snap) is True
    assert f.read_text(encoding="utf-8") == "orijinal = 1\n"


# ─── syntax_check (alt süreç) ───

def test_syntax_check_gecerli(tmp_path):
    f = tmp_path / "ok.py"
    f.write_text("x = 1\n", encoding="utf-8")
    ok, _ = TR.syntax_check(f)
    assert ok is True
