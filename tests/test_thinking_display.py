"""ui/thinking_display birim testleri: metin sarma yardımcısı."""
from ui import thinking_display as T


def test_wrap_kisa_metin():
    assert T._wrap("kısa", width=40) == ["kısa"]


def test_wrap_bos_satir_korunur():
    assert T._wrap("a\n\nb", width=40) == ["a", "", "b"]


def test_wrap_uzun_satir_bolunur():
    uzun = "kelime " * 30
    out = T._wrap(uzun, width=40)
    assert len(out) > 1
    assert all(len(l) <= 40 for l in out)      # her satır genişlik sınırında


def test_wrap_prefix_eklenir():
    out = T._wrap("satır", prefix="> ", width=40)
    assert out[0].startswith("> ")


def test_term_width_makul():
    w = T._term_width()
    assert w >= 40
