"""scripts/online.sh: kök çözümü (git toplevel, /.. EKLEME) + hızlı-çökme koruması."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "online.sh"

pytestmark = pytest.mark.skipif(not shutil.which("bash"), reason="bash yok")


def _repo(tmp_path):
    """scripts/online.sh içeren minimal git repo + daima exit 1 veren stub python."""
    r = tmp_path / "losmanchos"
    (r / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, r / "scripts" / "online.sh")
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    bind = tmp_path / "bin"
    bind.mkdir()
    (bind / "python").write_text("#!/usr/bin/env bash\nexit 1\n")  # webterm'i taklit: hemen çök
    (bind / "python").chmod(0o755)
    return r, bind


def _run(r, bind, maxfail=2, timeout=30):
    env = dict(os.environ, PATH=f"{bind}:{os.environ['PATH']}", LOS_MAXFAIL=str(maxfail))
    return subprocess.run(["bash", "scripts/online.sh", "8199"], cwd=str(r), env=env,
                          capture_output=True, text=True, timeout=timeout)


def test_kok_git_toplevel_parent_degil(tmp_path):
    """Kök = repo kökü (git toplevel), üst dizini DEĞİL; live/ repo içinde oluşur."""
    r, bind = _repo(tmp_path)
    p = _run(r, bind)
    assert f"kök={r}" in p.stdout                    # ROOT doğru repo
    assert (r / "live" / "log.md").exists()          # note_live doğru dizine yazdı
    assert not (tmp_path / "live").exists()           # üst dizine YAZMADI


def test_hizli_cokme_korumasi_durur(tmp_path):
    """Üst üste MAXFAIL hızlı çökmede supervisor sonsuza dönmez, exit!=0 ile durur."""
    r, bind = _repo(tmp_path)
    p = _run(r, bind, maxfail=2)
    assert p.returncode == 1
    assert "hızlı çökme" in p.stdout
