"""tools/project birim testleri: görev başına proje klasörü yönetimi."""
import pytest
from tools import project as P


@pytest.fixture
def projdir(tmp_path, monkeypatch):
    import config
    d = tmp_path / "projects"
    d.mkdir()
    monkeypatch.setattr(config.CONFIG, "projects_dir", d)
    return d


def test_create_project_yapisi(projdir):
    pr = P.create_project("Test APK!")
    assert pr["path"].exists()
    assert (pr["path"] / "decompiled").exists()
    assert (pr["path"] / "modified").exists()
    assert (pr["path"] / "output").exists()
    # güvensiz karakterler temizlendi
    assert "!" not in pr["name"] and pr["name"].startswith("Test_APK_")


def test_import_file(projdir, tmp_path):
    pr = P.create_project("x")
    src = tmp_path / "kaynak.apk"
    src.write_bytes(b"APKDATA")
    dest = P.import_file(pr, str(src))
    assert dest and dest.exists() and dest.read_bytes() == b"APKDATA"
    assert pr["source"] == dest


def test_import_olmayan_dosya_none(projdir):
    pr = P.create_project("x")
    assert P.import_file(pr, "/yok/olan/dosya.apk") is None


def test_list_projects_yeniden_eskiye(projdir):
    import time
    P.create_project("ilk"); time.sleep(0.02); P.create_project("son")
    lst = P.list_projects()
    assert len(lst) == 2
    # en yeni başta (mtime azalan)
    assert lst[0].stat().st_mtime >= lst[1].stat().st_mtime


def test_list_projects_dizin_yoksa_bos(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "projects_dir", tmp_path / "yok")
    assert P.list_projects() == []
