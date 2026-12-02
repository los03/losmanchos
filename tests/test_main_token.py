"""Token yokken losmanchos.main çıplak traceback değil net mesaj + exit 1 vermeli."""
import sys
import pytest

import losmanchos
from agent.client import DeepSeekError


def test_token_yoksa_net_mesaj_ve_exit1(monkeypatch, capsys):
    def _boom(*a, **k):
        raise DeepSeekError("Token bulunamadı.")
    monkeypatch.setattr(losmanchos, "make_client", _boom)
    monkeypatch.setattr(sys, "argv", ["losmanchos.py", "--no-update"])
    with pytest.raises(SystemExit) as ei:
        losmanchos.main()
    assert ei.value.code == 1
    out = capsys.readouterr()
    txt = out.out + out.err
    assert "Token bulunamadı" in txt
    assert "LOS_PROVIDER" in txt          # kullanıcıya çıkış yolu gösterilir
    assert "Traceback" not in txt
