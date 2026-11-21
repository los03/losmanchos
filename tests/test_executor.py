"""Evrim kapısı agent/executor.py yamasında bu dosyayı çalıştırır (test_<ad>.py kuralı)."""
from tests.test_risk import *  # noqa: F401,F403  risk sınıflandırıcı
from tests.test_static import test_sandbox_yasaklari  # noqa: F401


def test_basit_komut_calisir():
    from agent.executor import run
    r = run("echo merhaba")
    assert r.exit_code == 0 and "merhaba" in r.output
