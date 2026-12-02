"""SHORT sinir ağı görünümü: şablonda var, 6 adım katmanı STGO'ya bağlı, ?graf eski görünümü korur."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_net_gorunumu_sablonda():
    assert "window.netStage=" in T and "window.netTool=" in T
    assert "stageShow=function" in T and "toolEv=function" in T


def test_net_graf_ile_kapanir_ve_yalniz_short():
    assert "if(!SHORT||/graf/.test(location.search))return;" in T


def test_net_katman_sayisi_adim_sayisina_esit():
    import re
    cn = re.search(r"CN=\[([\d,]+)\]", T).group(1).split(",")
    stgo = re.search(r"STGO=\[([^\]]+)\]", T).group(1).split(",")
    assert len(cn) == len(stgo) == 6
