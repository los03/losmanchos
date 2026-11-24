"""tools/diff birim testleri: dosya snapshot + değişiklik diff'i."""
import pytest
from pathlib import Path
from tools import diff as D


@pytest.fixture
def snapdir(tmp_path, monkeypatch):
    sd = tmp_path / "snaps"
    sd.mkdir()
    monkeypatch.setattr(D, "SNAP_DIR", sd)
    return sd


def test_snapshot_ve_diff(snapdir, tmp_path):
    f = tmp_path / "m.py"
    f.write_text("satir1\nsatir2\n", encoding="utf-8")
    assert D.snapshot(f) is True
    f.write_text("satir1\nDEGISTI\n", encoding="utf-8")
    out = D.diff_since(f)
    assert "satir2" in out and "DEGISTI" in out


def test_snapshot_yoksa_diff_bos(snapdir, tmp_path):
    f = tmp_path / "m.py"
    f.write_text("x\n", encoding="utf-8")
    assert D.diff_since(f) == ""         # snapshot yok


def test_degisiklik_yoksa_diff_bos(snapdir, tmp_path):
    f = tmp_path / "m.py"
    f.write_text("ayni\n", encoding="utf-8")
    D.snapshot(f)
    assert D.diff_since(f) == ""         # değişmedi


def test_snapshot_olmayan_dosya_false(snapdir, tmp_path):
    assert D.snapshot(tmp_path / "yok.py") is False


def test_cleanup_old(snapdir, tmp_path):
    import os, time
    f = tmp_path / "m.py"; f.write_text("x\n", encoding="utf-8")
    D.snapshot(f)
    snap = next(snapdir.glob("*"))
    eski = time.time() - 10 * 86400
    os.utime(snap, (eski, eski))
    D.cleanup_old(max_age_days=7)
    assert not snap.exists()             # 10 gün eski -> silindi
