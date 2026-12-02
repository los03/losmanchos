"""tools/notify birim testleri: Termux bildirim/titreşim (yoksa zarif başarısız)."""
from tools import notify as N


def test_notify_komut_cagirir(monkeypatch):
    captured = {}
    import subprocess
    monkeypatch.setattr(subprocess, "run",
                        lambda cmd, **k: captured.update(cmd=cmd))
    out = N.notify("Başlık", "içerik")
    assert "Başlık" in out
    assert captured["cmd"][0] == "termux-notification"


def test_notify_komut_yoksa_zarif(monkeypatch):
    import subprocess
    def boom(*a, **k): raise FileNotFoundError("termux-notification yok")
    monkeypatch.setattr(subprocess, "run", boom)
    out = N.notify("x")
    assert "hata" in out.lower()        # çökmez, hata mesajı döner


def test_vibrate(monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: None)
    assert N.vibrate(100) == "OK"


def test_vibrate_hata(monkeypatch):
    import subprocess
    def boom(*a, **k): raise FileNotFoundError()
    monkeypatch.setattr(subprocess, "run", boom)
    assert N.vibrate() == "Hata"
