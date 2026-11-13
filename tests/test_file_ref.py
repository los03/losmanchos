from tools.file_ref import read_file, file_info


def test_file_info_missing():
    r = file_info("/tmp/yok_boyle_dosya_xyz")
    assert not r["exists"]


def test_read_file_missing():
    r = read_file("/tmp/yok_boyle_dosya_xyz")
    assert "yok" in r.lower() or "❌" in r
