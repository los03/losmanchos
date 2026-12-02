"""tools/apk_tools birim testleri: apktool/zipalign/apksigner sarmalayıcıları.

Araçlar sandbox'ta yok; _run FileNotFoundError'ı 'Komut yok' olarak döndürür,
eksik dosya yolları erken bildirir. subprocess monkeypatch ile başarı yolu da test."""
import pytest
from tools import apk_tools as A


@pytest.fixture
def work(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    return tmp_path


def test_run_komut_yok():
    code, out = A._run(["kesinlikle_olmayan_komut_xyz"])
    assert code == -1 and "Komut yok" in out


def test_check_tools_dict():
    t = A.check_tools()
    assert isinstance(t, dict) and "apktool" in t and isinstance(t["apktool"], bool)


def test_decompile_apk_yok(work):
    assert "APK yok" in A.decompile("olmayan.apk")


def test_build_dizin_yok(work):
    assert "Dizin yok" in A.build("olmayan_dizin")


def test_decompile_basari(work, monkeypatch):
    (work / "a.apk").write_bytes(b"PK\x03\x04")
    import subprocess
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: type("R", (), {"returncode": 0, "stdout": "ok", "stderr": ""})())
    out = A.decompile("a.apk", out_dir=str(work / "out"))
    assert out.startswith("OK:")


def test_verify_apk_yok(work):
    assert "APK yok" in A.verify("yok.apk")
