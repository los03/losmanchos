"""async_exec birim testleri: paralel komut çalıştırma + güvenlik zemini.

run_parallel komutları eşzamanlı çalıştırır; yasak komut safety.check'te
engellenmeli (çalıştırılmamalı), boş liste boş sonuç dönmeli."""
import pytest
from agent import async_exec as AE


@pytest.fixture(autouse=True)
def workdir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "cmd_timeout", 10)


def test_bos_liste_bos_sonuc():
    assert AE.run_parallel([]) == []


def test_paralel_echo_calisir():
    res = AE.run_parallel(["echo merhaba", "echo dunya"])
    outs = " ".join(r["output"] for r in res)
    assert "merhaba" in outs and "dunya" in outs
    assert all(r["ok"] for r in res)


def test_yasak_komut_calistirilmaz(monkeypatch):
    # safety.check yasaklarsa komut ÇALIŞMADAN skipped döner
    monkeypatch.setattr(AE.safety, "check",
                        lambda cmd: (False, "YASAK: tehlikeli") if "tehlikeli" in cmd else (True, ""))
    res = AE.run_parallel(["echo guvenli", "tehlikeli komut"])
    by_ok = {r["ok"] for r in res}
    assert False in by_ok                         # yasak olan ok değil
    yasak = [r for r in res if not r["ok"]][0]
    assert "YASAK" in (yasak.get("skipped", "") + yasak.get("output", ""))


def test_basarisiz_komut_ok_false():
    res = AE.run_parallel(["false"])              # exit!=0
    assert res[0]["ok"] is False
