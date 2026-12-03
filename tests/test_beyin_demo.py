"""tools/beyin_demo: demo döngüsü enjeksiyonu (hızlı; tam build gerektirmez)."""
import pytest

from tools import beyin_demo


def test_inject_sona_ekler():
    h = beyin_demo.inject("<html><body><script>1</script></body></html>")
    assert h.count("</body></html>") == 1 and "stageShow" in h and h.index("stageShow") > h.index("<script>1")


def test_inject_govde_yoksa_hata():
    with pytest.raises(ValueError):
        beyin_demo.inject("<html>yok</html>")


def test_help_ve_bilinmeyen_secenek_html_basmaz():
    """'--help' eskiden senaryo adi sayilip HTML basiyordu (koke '--help' adli dosya dustu)."""
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "tools.beyin_demo", "--help"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "kullanim" in r.stdout and "<html" not in r.stdout
    r = subprocess.run([sys.executable, "-m", "tools.beyin_demo", "--bilinmeyen"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and "<html" not in r.stdout
