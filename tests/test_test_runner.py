"""agent/test_runner.py (HAKEM dosyasi — burada yalniz test): tanimsiz isim, sentaks, snapshot/rollback."""
from agent import test_runner as tr


def test_undefined_names_tanimsizi_yakalar():
    assert tr.undefined_names("x = y + 1\n") == [(1, "y")]


def test_undefined_names_tanimlilari_temiz_sayar():
    src = ("import os\nfrom a import b\n\ndef f(p, *q, **k):\n    z = p\n    return os, b, z, q, k\n"
           "class C: pass\nfor i in range(3): print(i, C, f)\n")
    assert tr.undefined_names(src) == []


def test_undefined_names_import_star_muaf():
    assert tr.undefined_names("from m import *\nprint(bilinmeyen)\n") == []


def test_undefined_names_nameerror_korumali_blok_muaf():
    src = "try:\n    opsiyonel\nexcept NameError:\n    pass\n"
    assert tr.undefined_names(src) == []
    assert tr.undefined_names("try:\n    opsiyonel\nexcept ValueError:\n    pass\n") == [(2, "opsiyonel")]


def test_static_check(tmp_path):
    ok = tmp_path / "ok.py"; ok.write_text("a = 1\nprint(a)\n", encoding="utf-8")
    bad = tmp_path / "bad.py"; bad.write_text("print(yok)\n", encoding="utf-8")
    syn = tmp_path / "syn.py"; syn.write_text("def (:\n", encoding="utf-8")
    assert tr.static_check(ok) == (True, "OK")
    ok2, msg = tr.static_check(bad)
    assert not ok2 and "yok" in msg and "satir 1" in msg
    ok3, msg3 = tr.static_check(syn)
    assert not ok3 and msg3.startswith("syntax:")


def test_syntax_check(tmp_path):
    g = tmp_path / "g.py"; g.write_text("x = [1, 2]\n", encoding="utf-8")
    b = tmp_path / "b.py"; b.write_text("x = [1, 2\n", encoding="utf-8")
    assert tr.syntax_check(g) == (True, "OK")
    ok, msg = tr.syntax_check(b)
    assert ok is False and msg


def test_snapshot_ve_rollback(tmp_path):
    f = tmp_path / "tr_snap_unique_demo.py"
    f.write_text("orijinal\n", encoding="utf-8")
    snap = tr.snapshot_file(f)
    assert snap is not None and snap.exists()
    f.write_text("bozuk\n", encoding="utf-8")
    assert tr.rollback_file(f, snap) is True
    assert f.read_text(encoding="utf-8") == "orijinal\n"
    snap.unlink()


def test_snapshot_olmayan_dosya_none(tmp_path):
    assert tr.snapshot_file(tmp_path / "yok.py") is None
    assert tr.rollback_file(tmp_path / "x.py", tmp_path / "yok.snap") is False
