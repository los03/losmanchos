# -*- coding: utf-8 -*-
"""Beyin sayfası mercekleri: ısı / zayıflık / bölge / etki (şablonda ayrı <script> bloğu)."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_mercek_blogu_ve_kancalar():
    for k in ("function lensCalc", "function impactCalc", "function drawZones", "LNAMES", 'id="lens"' if False else 'b.id="lens"'):
        assert k in T, k
    assert 'if(typeof drawZones==="function")drawZones();drawBrain();' in T      # bolge halkalari dugumlerin altinda
    assert 'LENS===4?IMP[n.id]!=null:nb.has(n.id)' in T                          # etki: dolayli bagimlilar sonmez
    assert T.rstrip().endswith("</body></html>") and T.count("<script>") == T.count("</script>")


def test_mercek_hata_yutar_ana_sayfayi_bozmaz():
    """Mercek kodu ayri <script>: ana betikten SONRA gelir (nc/info/X/Y/feed global)."""
    i_main = T.index("</script>")
    assert T.index("function lensCalc") > i_main
