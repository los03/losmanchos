"""tools/beyin_demo: demo döngüsü enjeksiyonu (hızlı; tam build gerektirmez)."""
import pytest

from tools import beyin_demo


def test_inject_sona_ekler():
    h = beyin_demo.inject("<html><body><script>1</script></body></html>")
    assert h.count("</body></html>") == 1 and "stageShow" in h and h.index("stageShow") > h.index("<script>1")


def test_inject_govde_yoksa_hata():
    with pytest.raises(ValueError):
        beyin_demo.inject("<html>yok</html>")
