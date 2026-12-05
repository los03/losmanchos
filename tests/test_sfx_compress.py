"""Ses sikistirma: tepe sabit, sessiz sesler yukselir, sessizlik/bos tampon bozulmaz."""
from tools import sfx_render


def test_compress_tepe_sabit_sessiz_yukselir():
    buf = [0.0, 0.02, -0.02, 0.5, -0.5, 0.0]
    out = sfx_render.compress(buf)
    assert abs(max(abs(x) for x in out) - 0.85) < 1e-9
    assert abs(out[1]) > abs(buf[1]) * 1.8          # sessiz ~ +5 dB ustu
    assert out[0] == 0.0 and out[-1] == 0.0


def test_compress_bos_ve_sessiz():
    assert sfx_render.compress([]) == []
    assert sfx_render.compress([0.0, 0.0]) == [0.0, 0.0]
