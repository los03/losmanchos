"""beyin_template.html'i gerçekten çalıştıran sahte-DOM smoke (bağımlılıksız, Node ile).
Katı canvas stub'u geçersiz renk/negatif yarıçap/NaN'de fırlatır -> donma/çizim hataları yakalanır.
Node yoksa SKIP (CI güvenli)."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SMOKE = ROOT / "tools" / "beyin_smoke.mjs"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(not NODE, reason="node yok")


def test_beyin_sayfasi_cizim_hatasiz():
    r = subprocess.run([NODE, str(SMOKE), "240"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, "smoke başarısız:\n" + r.stdout + r.stderr
    assert "SMOKE OK" in r.stdout
