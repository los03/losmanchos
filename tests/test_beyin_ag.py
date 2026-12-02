"""SHORT sinir ağı: MEVCUT nöronlar katmanlara dizilir (yeni nöron/ikinci tuval YOK); ?graf tüm grafı korur."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_net_mevcut_norolari_katmanlar():
    assert "MEVCUT nöronlar" in T and "LY=[[],[],[],[],[],[]]" in T
    assert 'createElement("canvas")' not in T.split("MEVCUT nöronlar")[1]


def test_net_graf_ile_kapanir_ve_yalniz_short():
    assert "if(!SHORT||/graf/.test(location.search))return;" in T


def test_net_olaylara_baglanir():
    assert "stageShow=function(e){o1(e);try{wave(e)}" in T
