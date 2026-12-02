"""SHORT sinir ağı v3: TÜM nöronlar görünür, katman=BFS derinliği (elle seçim yok), olay yaktığı nöronu parlatır; ?graf eski görünüm."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_net_v3_tum_noronlar_bfs_katman():
    assert "SINIR AĞI v3" in T and "HEPSİ görünür" in T
    assert "BFS derinliği" in T and "n.nl=l" in T
    assert 'createElement("canvas")' not in T.split("SINIR AĞI v3")[1]


def test_net_graf_ile_kapanir_ve_yalniz_short():
    assert "if(!SHORT||/graf/.test(location.search))return;" in T


def test_net_olaylara_baglanir():
    assert "stageShow=function(e){o1(e);try{wave(e)}" in T
