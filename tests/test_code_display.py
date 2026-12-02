"""ui/code_display birim testleri: dosya uzantısı → dil tespiti."""
from ui import code_display as C


def test_lang_for_python():
    assert C.lang_for("agent/loop.py") == "python"


def test_lang_for_bilinmeyen_text():
    assert C.lang_for("dosya.bilinmeyenuzanti") == "text"


def test_lang_for_uzantisiz_text():
    assert C.lang_for("Makefile") == "text"


def test_lang_for_tutarli():
    # aynı uzantı her zaman aynı dili verir
    assert C.lang_for("a.py") == C.lang_for("b/c/d.py")
