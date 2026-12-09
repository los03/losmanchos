"""scripts/commons_video.py: ağ YOK. Lisans filtresi + ATIF + (ffmpeg varsa) sentetik görselle video."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

_p = Path(__file__).resolve().parents[1] / "scripts" / "commons_video.py"
_s = importlib.util.spec_from_file_location("commons_video", _p)
cv = importlib.util.module_from_spec(_s)
_s.loader.exec_module(cv)


def _sayfa(idx, title, lic, w=1600, mime="image/jpeg", desc="Barış Manço konserde", artist="<a>Ali Veli</a>"):
    return {"index": idx, "title": title, "imageinfo": [{
        "mime": mime, "width": w, "url": "https://u/x.jpg", "thumburl": "https://u/t.jpg",
        "descriptionurl": "https://commons.wikimedia.org/wiki/" + title,
        "extmetadata": {"LicenseShortName": {"value": lic}, "ImageDescription": {"value": desc},
                        "Artist": {"value": artist}, "LicenseUrl": {"value": "https://cc/by-sa/4.0"}}}]}


def test_lisans_filtresi():
    ok = lambda lic: cv.lisans_uygun({"extmetadata": {"LicenseShortName": {"value": lic}}})
    for lic in ("CC BY-SA 4.0", "CC BY 2.0", "CC0", "Public domain"):
        assert ok(lic), lic
    for lic in ("CC BY-NC 2.0", "CC BY-ND 4.0", "Fair use", "All rights reserved", "", "Unknown license"):
        assert not ok(lic), lic


def test_adaylar_filtreler_ve_atif(tmp_path):
    pages = {
        "1": _sayfa(1, "File:Telifli.jpg", "All rights reserved"),
        "2": _sayfa(2, "File:Kucuk.jpg", "CC BY-SA 4.0", w=300),
        "3": _sayfa(3, "File:Baska.jpg", "CC BY-SA 4.0", desc="başka biri"),
        "4": _sayfa(4, "File:Svg.svg", "CC BY-SA 4.0", mime="image/svg+xml"),
        "5": _sayfa(5, "File:Manco.jpg", "CC BY-SA 4.0"),
        "6": _sayfa(6, "File:NC.jpg", "CC BY-NC 2.0"),
    }
    c = cv.adaylar(pages, "Barış Manço")
    assert [x["title"] for x in c] == ["File:Manco.jpg"]
    assert c[0]["artist"] == "Ali Veli"           # HTML temizlendi
    cv.atif_yaz(c[0], tmp_path / "ATIF.md")
    t = (tmp_path / "ATIF.md").read_text(encoding="utf-8")
    assert "Ali Veli" in t and "CC BY-SA 4.0" in t and "benzer paylaşım" in t


def test_uygun_yoksa_hata_kodu(monkeypatch, tmp_path):
    monkeypatch.setattr(cv, "ara", lambda ad: {"1": _sayfa(1, "File:X.jpg", "All rights reserved")})
    assert cv.main(["--out", str(tmp_path)]) == 2


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg yok")
def test_video_sentetik_gorselle(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    img = tmp_path / "g.jpg"
    PIL.new("RGB", (900, 1200), (40, 90, 160)).save(img)      # dikey, sentetik (gerçek kişi görseli DEĞİL)
    out = tmp_path / "v.mp4"
    cv.video_yap(img, out, "Test Başlık", "Foto: X / Commons / CC BY-SA 4.0", 2, tmp_path)
    assert out.exists() and out.stat().st_size > 1000
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                       capture_output=True, text=True)
    assert 1.5 < float(r.stdout.strip()) < 2.6
