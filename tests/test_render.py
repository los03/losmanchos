"""ui/render birim testleri: renk interpolasyon yardımcıları (saf matematik)."""
from ui import render as R


def test_lerp_hex_uclar():
    assert R._lerp_hex("#000000", "#ffffff", 0.0) == "#000000"
    assert R._lerp_hex("#000000", "#ffffff", 1.0) == "#ffffff"


def test_lerp_hex_orta():
    # 255*0.5 = 127.5 -> round -> 128 -> 0x80
    assert R._lerp_hex("#000000", "#ffffff", 0.5) == "#808080"


def test_night_color_gecerli_hex():
    for ratio in (0.0, 0.25, 0.5, 0.75, 1.0):
        c = R._night_color(ratio)
        assert c.startswith("#") and len(c) == 7
        int(c[1:], 16)            # geçerli hex (hata vermez)
