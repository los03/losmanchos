from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_json_export_wired():
    assert "function exportRun()" in T
    assert "ex.onclick=exportRun" in T
    assert "application/json" in T


def test_export_covers_hist_and_events():
    i = T.index("function exportRun()")
    body = T[i:i + 600]
    assert "hist:HIST" in body and "REC.map" in body
