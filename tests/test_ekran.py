"""tools/ekran.py: ekran okuma (görüntü + OCR/vision). Araç yoksa nazik; yakalayınca delege eder."""
import subprocess
import types

from tools import ekran as E


def _kok(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "_root", lambda: tmp_path)
    return tmp_path


def test_capture_arac_yoksa_nazik(tmp_path, monkeypatch):
    _kok(tmp_path, monkeypatch)
    monkeypatch.setattr(E.shutil, "which", lambda c: None)         # sandbox'ta /system/bin/screencap zaten yok
    # Android'de /system/bin/screencap GERÇEKTEN var; 'araci yok' dalını test etmek
    # için o dosya kontrolünü de yok say (aksi halde test yalnız x86'da geçer).
    monkeypatch.setattr(E.Path, "exists", lambda self: False, raising=False)
    yol, hata = E._capture()
    assert yol is None and "araci yok" in hata


def test_capture_screencap_basari(tmp_path, monkeypatch):
    _kok(tmp_path, monkeypatch)
    monkeypatch.setattr(E.shutil, "which", lambda c: "/x/" + c if c == "screencap" else None)

    def run(cmd, capture_output=False, timeout=None):
        # screencap -p <path> -> dosyayı oluştur
        p = cmd[-1]
        open(p, "wb").write(b"\x89PNG" + b"0" * 50)
        return types.SimpleNamespace(returncode=0, stderr=b"")
    monkeypatch.setattr(subprocess, "run", run)
    yol, hata = E._capture()
    assert hata is None and yol.exists() and yol.name.startswith("ekr_")


def test_capture_izin_reddi(tmp_path, monkeypatch):
    _kok(tmp_path, monkeypatch)
    monkeypatch.setattr(E.shutil, "which", lambda c: "/x/" + c if c == "screencap" else None)
    monkeypatch.setattr(subprocess, "run",
                        lambda cmd, **k: types.SimpleNamespace(returncode=1, stderr=b"Permission denied"))
    yol, hata = E._capture()
    assert yol is None and ("izin" in hata or "Permission" in hata)


def test_ekran_oku_delege(tmp_path, monkeypatch):
    _kok(tmp_path, monkeypatch)
    sahte = tmp_path / "ekr_1.png"
    sahte.write_bytes(b"x")
    monkeypatch.setattr(E, "_capture", lambda: (sahte, None))
    from tools import goruntu
    monkeypatch.setattr(goruntu, "_ocr", lambda yol: "EKRANDAKI YAZI")
    out = E.ekran_oku()
    assert "EKRANDAKI YAZI" in out and "ekr_1.png" in out


def test_ekran_oku_capture_hatasi(tmp_path, monkeypatch):
    _kok(tmp_path, monkeypatch)
    monkeypatch.setattr(E, "_capture", lambda: (None, "ekran alinamadi: izin"))
    assert "alinamadi" in E.ekran_oku()


def test_ekran_anlat_delege(tmp_path, monkeypatch):
    _kok(tmp_path, monkeypatch)
    sahte = tmp_path / "ekr_2.png"
    sahte.write_bytes(b"x")
    monkeypatch.setattr(E, "_capture", lambda: (sahte, None))
    from tools import goruntu
    monkeypatch.setattr(goruntu, "_anlat", lambda yol, soru="": f"ekranda tarayici var (soru={soru})")
    out = E.ekran_anlat("ne açık?")
    assert "tarayici" in out and "ne açık?" in out
