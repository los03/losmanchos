import shutil
import subprocess

import pytest

from tools import kapak, video_kontrol

ff = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg yok")


def _mk(path, sec=20, vol=1.0, size="1080x1920"):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}:r=30:d={sec}",
                    "-f", "lavfi", "-i", f"sine=f=440:d={sec}", "-af", f"volume={vol}", "-c:v", "libx264", "-preset",
                    "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)


def test_kapak_sigar_ve_png(tmp_path):
    pytest.importorskip("PIL")
    out = tmp_path / "k.png"
    r = kapak.render("What happens inside an AI's brain when it hunts down a bug?", out)
    assert out.exists() and out.stat().st_size > 5000
    assert r["font"] >= 48 and r["lines"]


def test_kapak_tum_senaryolar_hook_var():
    import json
    for s in json.loads((kapak.HERE / "senaryolar.json").read_text(encoding="utf-8")):
        assert s.get("hook") or s.get("ad")


@ff
def test_kontrol_iyi_video(tmp_path):
    p = tmp_path / "ok.mp4"
    _mk(p, 20, 4.0)
    r = video_kontrol.check(str(p))
    assert r["ok"], r


@ff
def test_kontrol_kisik_ses_hata(tmp_path):
    p = tmp_path / "kisik.mp4"
    _mk(p, 20, 0.02)
    r = video_kontrol.check(str(p))
    assert not r["ok"] and any("kisik" in e for e in r["errors"])


@ff
def test_kontrol_yanlis_cozunurluk_ve_kisa(tmp_path):
    p = tmp_path / "yatay.mp4"
    _mk(p, 5, 0.8, "640x360")
    r = video_kontrol.check(str(p))
    assert any("cozunurluk" in e for e in r["errors"]) and any("kisa" in w for w in r["warnings"])


def test_gom_kapagi_mp4ya_gomer(tmp_path):
    import shutil
    import subprocess
    import pytest
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg yok")
    pytest.importorskip("PIL")
    from tools import kapak
    png = tmp_path / "k.png"
    kapak.render("Test kancasi", str(png))
    mp4 = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=160x288:d=1:r=10",
                    "-f", "lavfi", "-i", "sine=d=1", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(mp4)], check=True)
    assert kapak.gom(mp4, png) is True
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:stream_disposition=attached_pic",
                          "-of", "csv=p=0", str(mp4)], capture_output=True, text=True).stdout
    assert "video,1" in out and "audio" in out          # kapak gomuldu, ses korundu
    assert not (tmp_path / "v.mp4.kapak.tmp.mp4").exists()


def test_gom_hatada_dosyaya_dokunmaz(tmp_path):
    from tools import kapak
    bozuk = tmp_path / "x.mp4"
    bozuk.write_bytes(b"degil")
    assert kapak.gom(bozuk, tmp_path / "yok.png") is False
    assert bozuk.read_bytes() == b"degil"
