"""Beyin sablonu: TR yorum satirlari videoda '# …' yer tutucusu birakmaz (satir tamamen cikar)."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_tr_yorum_satiri_yer_tutucu_birakmaz():
    assert '"# …"' not in T
    assert "return null" in T and "filter(function(l){return l!==null})" in T
