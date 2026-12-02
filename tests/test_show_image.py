"""tools/show_image.py: ağ ve alt süreç tamamen mock'lu; URL/önbellek/seçim mantığı."""
import json
import sys

import pytest

from tools import show_image as S


@pytest.fixture(autouse=True)
def _cache(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "_CACHE_DIR", str(tmp_path))
    return tmp_path


def test_download_uzanti_ve_guvenli_ad(monkeypatch, _cache):
    monkeypatch.setattr(S, "_http_get", lambda url, timeout=20: b"IMG")
    p = S._download("https://x.org/a/foto.PNG?w=1", name_hint="../../etc/pass wd")
    assert p.endswith(".png") and p.startswith(str(_cache))
    assert "/etc/" not in p[len(str(_cache)):] and " " not in p
    assert open(p, "rb").read() == b"IMG"
    # uzantı yoksa .jpg; ad 50 karakterle sınırlı
    p2 = S._download("https://x.org/raw", name_hint="a" * 80)
    assert p2.endswith(".jpg") and len(p2.rsplit("/", 1)[1]) <= 54


def test_wikipedia_image_thumb_oncelikli(monkeypatch):
    data = {"query": {"pages": {"1": {"thumbnail": {"source": "T"}, "original": {"source": "O"}}}}}
    monkeypatch.setattr(S, "_http_get", lambda url, timeout=20: json.dumps(data).encode())
    assert S.wikipedia_image("x") == "T"
    data["query"]["pages"]["1"].pop("thumbnail")
    assert S.wikipedia_image("x") == "O"
    data["query"]["pages"]["1"].pop("original")
    assert S.wikipedia_image("x") is None


def test_wikipedia_image_hata_none_doner(monkeypatch, capsys):
    def boom(url, timeout=20):
        raise OSError("ag yok")
    monkeypatch.setattr(S, "_http_get", boom)
    assert S.wikipedia_image("x") is None
    assert "wikipedia" in capsys.readouterr().err


def test_google_images_gstatic_filtrelenir(monkeypatch):
    html = ('<img src="https://encrypted-tbn0.gstatic.com/a.jpg">'
            '<a href="https://site.com/gercek.png">x</a>')
    monkeypatch.setattr(S, "_http_get", lambda url, timeout=20: html.encode())
    assert S.google_images("kedi") == "https://site.com/gercek.png"
    # yalnız google statikleri varsa ilk URL'ye düşer, hiç yoksa None
    monkeypatch.setattr(S, "_http_get", lambda url, timeout=20: b'<img src="https://x.gstatic.com/a.jpg">')
    assert S.google_images("kedi") == "https://x.gstatic.com/a.jpg"
    monkeypatch.setattr(S, "_http_get", lambda url, timeout=20: b"yok")
    assert S.google_images("kedi") is None


def test_embedded_onbellekten_gelir_ve_url_dener(monkeypatch, _cache):
    calls = []

    def dl(u, name_hint="img"):
        calls.append(u)
        if len(calls) == 1:
            raise OSError("olu url")
        p = _cache / "baris_manco_embedded.jpg"
        p.write_bytes(b"x" * 2000)
        return str(p)
    monkeypatch.setattr(S, "_download", dl)
    p = S.fetch_embedded_baris_manco()
    assert p.endswith("baris_manco_embedded.jpg") and len(calls) == 2   # ilk çalışmayan atlandı
    # önbellek >1000 bayt ise indirme hiç denenmez
    monkeypatch.setattr(S, "_download", lambda *a, **k: pytest.fail("indirmemeliydi"))
    assert S.fetch_embedded_baris_manco() == p


def test_embedded_hepsi_basarisiz_none(monkeypatch):
    def boom(*a, **k):
        raise OSError("x")
    monkeypatch.setattr(S, "_download", boom)
    assert S.fetch_embedded_baris_manco() is None


def test_show_dosya_yok_false(capsys):
    assert S.show("/yok/dosya.jpg") is False and S.show(None) is False
    assert "dosya yok" in capsys.readouterr().err


def test_show_chafa_varsa_onu_kullanir(monkeypatch, tmp_path):
    img = tmp_path / "a.png"
    img.write_bytes(b"x")
    ran = []
    monkeypatch.setattr(S.shutil, "which", lambda n: "/usr/bin/chafa")
    monkeypatch.setattr(S.subprocess, "run", lambda cmd, **k: ran.append(cmd))
    assert S.show(str(img), width=40) is True
    assert ran == [["/usr/bin/chafa", "--size", "40x", str(img)]]


def test_render_ansi_pillow_ile(monkeypatch, tmp_path, capsys):
    Image = pytest.importorskip("PIL.Image")
    img = tmp_path / "k.png"
    Image.new("RGB", (4, 4), (255, 0, 0)).save(img)
    assert S.render_ansi(str(img), width=4) is True
    out = capsys.readouterr().out
    assert "\x1b[48;5;196m" in out and out.rstrip().endswith("\x1b[0m")   # saf kırmızı = 16+36*5


def test_render_ansi_bozuk_dosya_false(tmp_path, capsys):
    pytest.importorskip("PIL")
    bad = tmp_path / "b.png"
    bad.write_bytes(b"png degil")
    assert S.render_ansi(str(bad)) is False
    assert "açılamadı" in capsys.readouterr().err


def test_main_argumansiz_ve_url_eksik(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["show_image"])
    with pytest.raises(SystemExit) as e:
        S.main()
    assert e.value.code == 1
    monkeypatch.setattr(sys, "argv", ["show_image", "--url"])
    with pytest.raises(SystemExit) as e:
        S.main()
    assert e.value.code == 1


def test_main_wikipedia_yolu_ve_bulunamadi(monkeypatch):
    shown = []
    monkeypatch.setattr(S, "wikipedia_image", lambda q: "https://w/x.jpg")
    monkeypatch.setattr(S, "_download", lambda u, name_hint="img": "/p.jpg")
    monkeypatch.setattr(S, "show", lambda p, width=80: shown.append(p) or True)
    monkeypatch.setattr(sys, "argv", ["show_image", "ankara", "kalesi"])
    with pytest.raises(SystemExit) as e:
        S.main()
    assert e.value.code == 0 and shown == ["/p.jpg"]
    # hiçbir kaynak bulamazsa çıkış 1
    monkeypatch.setattr(S, "wikipedia_image", lambda q: None)
    monkeypatch.setattr(S, "google_images", lambda q: None)
    with pytest.raises(SystemExit) as e:
        S.main()
    assert e.value.code == 1


def test_main_baris_manco_gomulu_yol(monkeypatch):
    monkeypatch.setattr(S, "fetch_embedded_baris_manco", lambda: "/g.jpg")
    monkeypatch.setattr(S, "wikipedia_image", lambda q: pytest.fail("gömülü varken aranmamalı"))
    monkeypatch.setattr(S, "show", lambda p, width=80: p == "/g.jpg")
    monkeypatch.setattr(sys, "argv", ["show_image", "Barış", "Manço"])
    with pytest.raises(SystemExit) as e:
        S.main()
    assert e.value.code == 0
