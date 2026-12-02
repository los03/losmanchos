"""tools/backup birim testleri: yıkıcı komut öncesi otomatik yedekleme."""
import pytest
from pathlib import Path
from tools import backup as B


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    import config
    work = tmp_path / "work"; bak = tmp_path / "bak"
    work.mkdir(); bak.mkdir()
    monkeypatch.setattr(config.CONFIG, "work_dir", work)
    monkeypatch.setattr(config.CONFIG, "backup_dir", bak)
    return work, bak


def test_extract_targets_rm_mv_redirect(dirs):
    work, _ = dirs
    t_rm = B.extract_targets("rm -rf /sdcard/onemli")
    assert any(str(p).endswith("/sdcard/onemli") for p in t_rm)
    t_mv = B.extract_targets("mv kaynak hedef")
    adlar = {p.name for p in t_mv}
    assert "kaynak" in adlar and "hedef" in adlar
    t_rd = B.extract_targets("echo veri > cikti.txt")
    assert any(p.name == "cikti.txt" for p in t_rd)


def test_should_backup_disari_true(dirs, tmp_path):
    f = tmp_path / "disari.txt"      # work/bak dışında
    f.write_text("x", encoding="utf-8")
    assert B.should_backup(f) is True


def test_should_backup_kucuk_work_ici_false(dirs):
    work, _ = dirs
    f = work / "kucuk.txt"; f.write_text("az", encoding="utf-8")
    assert B.should_backup(f) is False


def test_should_backup_olmayan_false(dirs):
    assert B.should_backup(Path("/yok/olan")) is False


def test_auto_backup_yedekler(dirs, tmp_path):
    f = tmp_path / "hedef.txt"       # work dışı -> yedeklenir
    f.write_text("değerli veri", encoding="utf-8")
    saved = B.auto_backup(f"rm -rf {f}")
    assert saved and Path(saved[0]).exists()


def test_list_ve_restore(dirs):
    work, bak = dirs
    f = work / "x.txt"; f.write_text("orijinal", encoding="utf-8")
    dest = B.backup_path(f)
    assert dest.exists()
    assert len(B.list_backups()) == 1
    f.unlink()
    out = B.restore_latest()
    assert "Geri yüklendi" in out
    assert (work / "x.txt").exists()        # geri geldi


def test_restore_yedek_yok(dirs):
    assert "Yedek yok" in B.restore_latest()
