"""Evrim kapısı agent/loop.py yamasında bu dosyayı çalıştırır (test_<ad>.py kuralı)."""
from tests.test_loop_split import *  # noqa: F401,F403


def test_final_clean_bos_ve_metin():
    from agent.loop import _final_clean
    assert _final_clean("") == ""
    assert "merhaba" in _final_clean("merhaba dunya")
