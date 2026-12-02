"""tools/logs birim testleri: 1MB üzeri log rotasyonu."""
from tools import logs as L


def test_kucuk_log_donmez(tmp_path):
    f = tmp_path / "x.log"
    f.write_text("küçük\n", encoding="utf-8")
    assert L.rotate_if_needed(f) is False


def test_olmayan_log_false(tmp_path):
    assert L.rotate_if_needed(tmp_path / "yok.log") is False


def test_buyuk_log_rotate(tmp_path):
    f = tmp_path / "x.log"
    f.write_text("A" * (L.MAX_SIZE + 10), encoding="utf-8")
    assert L.rotate_if_needed(f) is True
    assert f.with_suffix(".log.1").exists()      # .log.1'e taşındı
    assert not f.exists()                         # orijinal gitti


def test_cleanup_old_backups(tmp_path):
    f = tmp_path / "x.log"
    fazla = f.with_suffix(f".log.{L.MAX_BACKUPS + 1}")
    fazla.write_text("eski", encoding="utf-8")
    L.cleanup_old_backups(f)
    assert not fazla.exists()                     # limitin üstü temizlendi
