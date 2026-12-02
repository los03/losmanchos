"""tools/goruntu.py: görme (vision) + yazı okuma (OCR) — yetenek/yapılandırma yoksa nazik."""
import subprocess
import types

import pytest

from tools import goruntu as G


@pytest.fixture
def cam(tmp_path, monkeypatch):
    """Sahte repo kökü: live/cam/ altında iki foto; _root'u tmp'ye çevir."""
    d = tmp_path / "live" / "cam"
    d.mkdir(parents=True)
    (d / "los_1000.jpg").write_bytes(b"\xff\xd8eski")
    (d / "los_2000.jpg").write_bytes(b"\xff\xd8yeni")      # en yeni
    monkeypatch.setattr(G, "_root", lambda: tmp_path)
    return tmp_path


def test_son_foto_en_yeniyi_secer(cam):
    assert G._son_foto().name == "los_2000.jpg"


def test_resolve_foto_yoksa(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "_root", lambda: tmp_path)       # cam dizini yok
    yol, hata = G._resolve("")
    assert yol is None and "foto yok" in hata


def test_resolve_gezinme_reddedilir(cam):
    for kotu in ["../x.jpg", "a/b.jpg", "../../etc/passwd"]:
        yol, hata = G._resolve(kotu)
        assert yol is None and hata                          # traversal bloklanır


def test_resolve_sadece_los_jpg(cam):
    yol, hata = G._resolve("baska.png")
    assert yol is None and "los_" in hata


def test_resolve_bos_son_fotoyu_verir(cam):
    yol, hata = G._resolve("")
    assert hata is None and yol.name == "los_2000.jpg"


# ----------------------------------------------------------------------- OCR
def test_ocr_tesseract_yoksa_nazik(cam, monkeypatch):
    monkeypatch.setattr(G.shutil, "which", lambda c: None)
    out = G.goru_oku("")
    assert "tesseract" in out and "yok" in out               # çökmeden yol gösterir


def test_ocr_metin_cikarir(cam, monkeypatch):
    monkeypatch.setattr(G.shutil, "which", lambda c: "/usr/bin/tesseract")

    def run(cmd, capture_output=False, text=False, timeout=None):
        if "--list-langs" in cmd:
            return types.SimpleNamespace(returncode=0, stdout="List:\neng\ntur\n", stderr="")
        assert cmd[0] == "tesseract" and "-l" in cmd and "tur+eng" in cmd   # tur mevcutsa seçilir
        return types.SimpleNamespace(returncode=0, stdout="Merhaba Dunya\n", stderr="")
    monkeypatch.setattr(subprocess, "run", run)
    assert G.goru_oku("") == "Merhaba Dunya"


def test_ocr_bos_yazi(cam, monkeypatch):
    monkeypatch.setattr(G.shutil, "which", lambda c: "/usr/bin/tesseract")
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="  \n", stderr=""))
    assert G.goru_oku("") == "yazi bulunamadi"


# -------------------------------------------------------------------- Vision
def test_vision_yapilandirilmamis(cam, monkeypatch):
    for k in ("LOS_VISION_BASE_URL", "LOS_OPENAI_BASE_URL", "LOS_VISION_MODEL", "LOS_OPENAI_MODEL"):
        monkeypatch.delenv(k, raising=False)
    out = G.goru_anlat("")
    assert "yapilandirilmamis" in out and "LOS_VISION_BASE_URL" in out


def test_vision_kill_switch(cam, monkeypatch):
    monkeypatch.setenv("LOS_VISION", "0")
    monkeypatch.setenv("LOS_VISION_BASE_URL", "http://x/v1")
    monkeypatch.setenv("LOS_VISION_MODEL", "m")
    assert "yapilandirilmamis" in G.goru_anlat("")


def test_vision_basarili_cagri(cam, monkeypatch):
    monkeypatch.setenv("LOS_VISION_BASE_URL", "http://vis/v1")
    monkeypatch.setenv("LOS_VISION_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("LOS_VISION_API_KEY", "gizli-anahtar")
    import httpx
    sent = {}

    def post(url, json=None, headers=None, timeout=None):
        sent["url"], sent["json"], sent["headers"] = url, json, headers
        return types.SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": "radyatör ve dantel perde"}}]},
        )
    monkeypatch.setattr(httpx, "post", post)
    out = G.goru_anlat("", "ne var?")
    assert out == "radyatör ve dantel perde"
    assert sent["url"].endswith("/chat/completions")
    c = sent["json"]["messages"][0]["content"]
    assert c[0]["text"] == "ne var?" and c[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert sent["headers"]["Authorization"] == "Bearer gizli-anahtar"


def test_vision_hata_redakte(cam, monkeypatch):
    monkeypatch.setenv("LOS_VISION_BASE_URL", "http://vis/v1")
    monkeypatch.setenv("LOS_VISION_MODEL", "m")
    import httpx

    def boom(*a, **k):
        raise httpx.ConnectError("baglanti yok")
    monkeypatch.setattr(httpx, "post", boom)
    out = G.goru_anlat("")
    assert "basarisiz" in out


def test_goru_son_birlesik(cam, monkeypatch):
    monkeypatch.setattr(G, "goru_anlat", lambda d="": "bir oda")
    monkeypatch.setattr(G, "goru_oku", lambda d="": "yazi bulunamadi")
    out = G.goru_son()
    assert "los_2000.jpg" in out and "bir oda" in out and "OCR" in out
