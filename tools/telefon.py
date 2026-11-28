"""Telefon kontrolu (Termux API) — ortam.probe()'un tespit ettigi yetenekleri KULLANILIR araca cevirir.

Her fonksiyon bir LLM aracidir. termux-api yoksa (Actions/sandbox) nazikce 'yok' doner,
cokmez. Boylece ajan ortamina gore davranir: telefondayken bildirim/pano/pil/fener/konum/
ses kullanir, degilken ayni cagri guvenle atlanir. Sir/gizli veri islemez.
"""
import json
import shutil
import subprocess

_TIMEOUT = 20


def _run(cmd):
    """termux-* komutunu calistir; (ok, cikti) dondur. Komut yoksa (False, 'yok')."""
    if not shutil.which(cmd[0]):
        return False, f"termux-api yok: {cmd[0]} bu ortamda degil (telefonda calisir)"
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=_TIMEOUT)
        if r.returncode != 0:
            return False, (r.stderr or r.stdout or "hata").strip()[:200]
        return True, (r.stdout or "").strip()
    except Exception as e:  # noqa: BLE001
        return False, str(e)[:200]


def telefon_bildirim(baslik: str, metin: str = "") -> str:
    """Telefona bildirim gonder (termux-notification). Ornek: telefon_bildirim('Los', 'recon bitti')."""
    ok, out = _run(["termux-notification", "--title", str(baslik), "--content", str(metin)])
    return "bildirim gonderildi" if ok else out


def telefon_pano_oku() -> str:
    """Telefon panosunu (clipboard) oku (termux-clipboard-get)."""
    ok, out = _run(["termux-clipboard-get"])
    return out if ok else out


def telefon_pano_yaz(metin: str) -> str:
    """Telefon panosuna metin yaz (termux-clipboard-set)."""
    ok, out = _run(["termux-clipboard-set", str(metin)])
    return "panoya yazildi" if ok else out


def telefon_pil() -> str:
    """Pil durumu: yuzde + sarj + sicaklik (termux-battery-status)."""
    ok, out = _run(["termux-battery-status"])
    if not ok:
        return out
    try:
        d = json.loads(out)
        return f"pil %{d.get('percentage','?')} · {d.get('status','?')} · {round(d.get('temperature',0),1)}C"
    except Exception:  # noqa: BLE001
        return out


def telefon_titret(ms: int = 300) -> str:
    """Telefonu titret (termux-vibrate -d <ms>)."""
    ok, out = _run(["termux-vibrate", "-d", str(int(ms))])
    return "titredi" if ok else out


def telefon_sesli_soyle(metin: str) -> str:
    """Metni telefonda sesli oku (termux-tts-speak) — basit sesli bildirim."""
    ok, out = _run(["termux-tts-speak", str(metin)])
    return "soylendi" if ok else out


def telefon_fener(ac: bool = True) -> str:
    """Arka fener (flaş) ac/kapa (termux-torch on|off)."""
    ok, out = _run(["termux-torch", "on" if ac else "off"])
    return ("fener acildi" if ac else "fener kapandi") if ok else out


def telefon_konum() -> str:
    """Yaklasik konum: enlem/boylam (termux-location; GPS/network). Izin gerekebilir."""
    ok, out = _run(["termux-location"])
    if not ok:
        return out
    try:
        d = json.loads(out)
        return f"enlem {d.get('latitude','?')}, boylam {d.get('longitude','?')} (±{d.get('accuracy','?')}m)"
    except Exception:  # noqa: BLE001
        return out


def telefon_kamera(kamera: str = "0", kayit: str = "") -> str:
    """Kameradan foto cek (termux-camera-photo). kamera: '0' arka, '1' on.
    GIZLILIK: goruntu YERELE kaydedilir ve dondurulen YOL verilir; repoya/bus'a YUKLENMEZ.
    'camera-info' yetenegini gercek 'gorme'ye cevirir. Ornek: telefon_kamera('0')."""
    import os
    import time as _t
    yol = kayit or os.path.expanduser(f"~/los_cam_{int(_t.time())}.jpg")
    ok, out = _run(["termux-camera-photo", "-c", str(kamera), yol])
    if not ok:
        return out
    sz = os.path.getsize(yol) if os.path.exists(yol) else 0
    return f"foto cekildi: {yol} ({sz} bayt). Goruntu repoya YUKLENMEDI (gizlilik). Gormek icin ayrica iste."


def telefon_kameralar() -> str:
    """Hangi kameralar var ve ozellikleri (termux-camera-info) — cekim ONCESI bakmak icin."""
    ok, out = _run(["termux-camera-info"])
    return out if ok else out


def telefon_kamera_yayinla(kamera: str = "0", en: str = "1024") -> str:
    """Foto cek + kucult + repoya live/cam/ koy ki BASKA OTURUM (git uzerinden) GORSUN.
    GIZLILIK + YETKI: goruntu OZEL reponun live/cam/ altina girer ve push edilir; yalniz
    kullanici acikca isteyince kullan. Isin bitince silinebilir. kamera '0' arka/'1' on.
    Normal 'telefon_kamera' goruntu yuklemez; bu arac BILEREK yukler."""
    import os
    import subprocess
    import tempfile
    import time as _t
    from pathlib import Path
    try:
        from config import CONFIG
        root = Path(CONFIG.base_dir)
    except Exception:  # noqa: BLE001
        root = Path.cwd()
    cam = root / "live" / "cam"
    cam.mkdir(parents=True, exist_ok=True)
    ts = int(_t.time())
    raw = os.path.join(tempfile.gettempdir(), f"los_raw_{ts}.jpg")
    ok, out = _run(["termux-camera-photo", "-c", str(kamera), raw])
    if not ok:
        return out
    final = cam / f"los_{ts}.jpg"
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-i", raw, "-vf", f"scale={int(en)}:-1", str(final)],
                       capture_output=True, timeout=30)
    if not final.exists():
        try:
            shutil.copy(raw, final)
        except Exception as e:  # noqa: BLE001
            return "kucultme/kopyalama hatasi: " + str(e)[:120]
    try:
        os.remove(raw)
    except OSError:
        pass
    sz = final.stat().st_size if final.exists() else 0
    if sz == 0:
        try:
            final.unlink()
        except OSError:
            pass
        return ("foto BOS (0 bayt) — kamera kare uretmedi. Olasi: Termux:API kamera izni verilmemis, "
                "kamera baska uygulamada acik/kilitli ya da ekran kapali. Izin ver + tekrar dene.")
    return f"yayinlandi: live/cam/{final.name} ({sz} bayt) — pull edilince gorulur"
