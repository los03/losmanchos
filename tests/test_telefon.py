"""tools/telefon.py: Termux API araçları — yetenek yoksa nazik, varsa doğru komut."""
import subprocess
import types

from tools import telefon as T


def _fake(ok_out, present=True):
    """which + subprocess.run'ı sahtele; çağrılan komutu kaydet."""
    calls = {}

    def which(c):
        calls["which"] = c
        return "/x/" + c if present else None

    def run(cmd, capture_output=False, text=False, timeout=None):
        calls["cmd"] = cmd
        return types.SimpleNamespace(returncode=0, stdout=ok_out, stderr="")
    return which, run, calls


def test_yetenek_yoksa_nazik(monkeypatch):
    monkeypatch.setattr(T.shutil, "which", lambda c: None)
    out = T.telefon_bildirim("a", "b")
    assert "yok" in out and "termux-notification" in out            # çökmeden 'yok'


def test_bildirim_dogru_komut(monkeypatch):
    which, run, calls = _fake("")
    monkeypatch.setattr(T.shutil, "which", which)
    monkeypatch.setattr(subprocess, "run", run)
    assert T.telefon_bildirim("Los", "recon bitti") == "bildirim gonderildi"
    assert calls["cmd"][0] == "termux-notification" and "Los" in calls["cmd"] and "recon bitti" in calls["cmd"]


def test_pil_json_ayristirir(monkeypatch):
    which, run, calls = _fake('{"percentage": 87, "status": "CHARGING", "temperature": 29.4}')
    monkeypatch.setattr(T.shutil, "which", which)
    monkeypatch.setattr(subprocess, "run", run)
    out = T.telefon_pil()
    assert "%87" in out and "CHARGING" in out


def test_pano_oku_yaz(monkeypatch):
    which, run, calls = _fake("panodaki metin")
    monkeypatch.setattr(T.shutil, "which", which)
    monkeypatch.setattr(subprocess, "run", run)
    assert T.telefon_pano_oku() == "panodaki metin"
    assert T.telefon_pano_yaz("yeni") == "panoya yazildi"
    assert calls["cmd"][0] == "termux-clipboard-set" and "yeni" in calls["cmd"]


def test_fener_ac_kapa(monkeypatch):
    which, run, calls = _fake("")
    monkeypatch.setattr(T.shutil, "which", which)
    monkeypatch.setattr(subprocess, "run", run)
    assert T.telefon_fener(True) == "fener acildi" and calls["cmd"][-1] == "on"
    assert T.telefon_fener(False) == "fener kapandi" and calls["cmd"][-1] == "off"


def test_kamera_cekim_dogru_komut_ve_gizlilik(monkeypatch):
    which, run, calls = _fake("")
    monkeypatch.setattr(T.shutil, "which", which)
    monkeypatch.setattr(subprocess, "run", run)
    out = T.telefon_kamera("1", kayit="/tmp/x.jpg")
    assert "foto cekildi" in out and "YUKLENMEDI" in out            # gizlilik: repoya yüklenmez
    assert calls["cmd"][0] == "termux-camera-photo" and "1" in calls["cmd"] and "/tmp/x.jpg" in calls["cmd"]


def test_kamera_yoksa_nazik(monkeypatch):
    monkeypatch.setattr(T.shutil, "which", lambda c: None)
    assert "yok" in T.telefon_kamera("0")


def test_kamera_yayinla_repoya_koyar(monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)

    def fake_run(cmd):                                     # termux-camera-photo -> ham dosyayı yaz
        open(cmd[-1], "wb").write(b"JPEGDATA")
        return True, ""
    monkeypatch.setattr(T, "_run", fake_run)
    monkeypatch.setattr(T.shutil, "which", lambda c: None)  # ffmpeg yok -> kopyala
    out = T.telefon_kamera_yayinla("0")
    assert "yayinlandi" in out and "live/cam/" in out
    imgs = list((tmp_path / "live" / "cam").glob("los_*.jpg"))
    assert len(imgs) == 1 and imgs[0].read_bytes() == b"JPEGDATA"


def test_komut_hatasinda_mesaj(monkeypatch):
    monkeypatch.setattr(T.shutil, "which", lambda c: "/x/" + c)
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr="izin yok"))
    assert "izin yok" in T.telefon_konum()
