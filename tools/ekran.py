"""Ekran okuma — ajan EKRANDA ne gosteriliyorsa onu okur (tarayici, uygulama, her sey).

web_ac bir sayfayi telefonun tarayicisinda/uygulamada acar ama icerigini GORMEZ (ayri,
kimliksiz bir fetch yapamadigi/giris gerektirdigi durumda). Bu modul o boslugu kapatir:
ekrani goruntuler, sonra OCR (yerel) ya da vision (ayarliysa) ile OKUR — yani ajan
giris yapilmis sayfayi/uygulamayi da 'gorur'.

  ekran_oku()        : ekran goruntusu al + OCR -> ekrandaki yazi (cevrimdisi).
  ekran_anlat(soru)  : ekran goruntusu al + vision -> ekranda ne oldugunu anlat (API ayarliysa).

GIZLILIK: ekran goruntusu PAROLA/ozel mesaj icerebilir. Bu yuzden goruntu YALNIZ yerelde
tutulur (live/ekran/, .gitignore'da — repoya PUSH EDILMEZ, kameradan farkli olarak). OCR
tamamen cevrimdisidir. ekran_anlat tek istisna: goruntuyu yapilandirilmis vision API'sine
yollar, bu yuzden acik opt-in (LOS_VISION_*) gerektirir. Yalniz kullanici isteyince kullan.
"""
import os
import shutil
import subprocess
import time as _t
from pathlib import Path

_TIMEOUT = 25


def _root() -> Path:
    try:
        from config import CONFIG
        return Path(CONFIG.base_dir)
    except Exception:  # noqa: BLE001
        return Path.cwd()


def _dir() -> Path:
    d = _root() / "live" / "ekran"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _redact(s: str) -> str:
    try:
        from agent import livesync
        return livesync._redact(str(s))
    except Exception:  # noqa: BLE001
        return str(s)


def _capture():
    """Ekran goruntusu al -> (Path, None) ya da (None, hata). Yerelde kalir (push edilmez).
    Dener: termux-screenshot, sonra Android screencap. Unrooted cihazda screencap izin
    isteyebilir; basarisizsa net hata doner."""
    ts = int(_t.time())
    raw = _dir() / f"ekr_{ts}.png"
    cmds = []
    if shutil.which("termux-screenshot"):
        cmds.append(["termux-screenshot", str(raw)])
    if shutil.which("screencap"):
        cmds.append(["screencap", "-p", str(raw)])
    elif Path("/system/bin/screencap").exists():
        cmds.append(["/system/bin/screencap", "-p", str(raw)])
    if not cmds:
        return None, ("ekran goruntusu araci yok — Termux'ta genelde 'screencap' (Android) "
                      "vardir; unrooted cihazda izin gerekebilir. 'termux-screenshot' eklentisi de olur.")
    son = "bilinmeyen hata"
    for cmd in cmds:
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=_TIMEOUT)
            if r.returncode == 0 and raw.exists() and raw.stat().st_size > 0:
                break
            son = (r.stderr or b"").decode("utf-8", "replace").strip()[:160] or f"cikis={r.returncode}"
        except Exception as e:  # noqa: BLE001
            son = _redact(str(e))[:160]
    else:
        try:
            raw.unlink()
        except OSError:
            pass
        return None, ("ekran alinamadi: " + son + " (unrooted cihazda screencap izin/erisim "
                      "kisitli olabilir; ekran acik olmali)")
    # kucult (OCR hizli + kucuk) — ffmpeg varsa jpg'e
    final = raw
    if shutil.which("ffmpeg"):
        jpg = _dir() / f"ekr_{ts}.jpg"
        subprocess.run(["ffmpeg", "-y", "-i", str(raw), "-vf", "scale=1080:-1", str(jpg)],
                       capture_output=True, timeout=30)
        if jpg.exists() and jpg.stat().st_size > 0:
            try:
                raw.unlink()
            except OSError:
                pass
            final = jpg
    return final, None


def ekran_oku() -> str:
    """Ekranda ne yaziyorsa oku (ekran goruntusu + OCR, cevrimdisi). Tarayici/uygulama fark etmez.
    web_ac ile acilan giris-yapilmis sayfayi da boylece okuyabilir. Ornek: ekran_oku()."""
    yol, hata = _capture()
    if hata:
        return hata
    from tools import goruntu
    metin = goruntu._ocr(yol)
    return f"[ekran: live/ekran/{yol.name}]\n{metin}"


def ekran_anlat(soru: str = "") -> str:
    """Ekranda ne oldugunu anlat (ekran goruntusu + vision). soru verilirse ona gore cevaplar.
    GIZLILIK: goruntuyu vision API'sine yollar (LOS_VISION_* ayarli olmali). Ornek: ekran_anlat()."""
    yol, hata = _capture()
    if hata:
        return hata
    from tools import goruntu
    return f"[ekran: live/ekran/{yol.name}]\n" + goruntu._anlat(yol, soru)
