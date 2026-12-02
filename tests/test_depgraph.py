from tools.depgraph import affected_by


def test_affected_missing():
    r = affected_by("/tmp/yok_boyle_dosya_xyz")
    assert "yok" in r.lower() or "❌" in r
