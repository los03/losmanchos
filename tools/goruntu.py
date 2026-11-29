"""Goruntu anlama — ajanin 'gorme' ve 'yazi okuma' yetileri.

Iki arac, ortama gore nazikce davranir (yoksa cokmez, acik mesaj doner):

  goru_oku(dosya)   : OCR. Yerel `tesseract` ile goruntudeki yaziyi cikarir.
                      Termux: pkg install tesseract tesseract-data-tur. Tamamen cevrimdisi.
  goru_anlat(dosya) : Vision. Goruntuyu anlatan bir aciklama uretir. OpenAI-uyumlu bir
                      vision modeli (LOS_VISION_* ya da LOS_OPENAI_*) yapilandiriliysa onu
                      kullanir; yoksa nasil ayarlanacagini soyler.
  goru_son()        : Son cekilen fotoyu hem okur (OCR) hem anlatir.

GIZLILIK: Bu araclar DISARI goruntu yuklemez; sadece yerelde duran live/cam/los_*.jpg
dosyalarini okur. TEK istisna goru_anlat: vision modeline goruntuyu (base64) GONDERIR —
yani harici bir API'ye cikar. Bu yuzden yalniz kullanici bir vision endpoint'i ACIKCA
yapilandirdiginda (LOS_VISION_* env) calisir; yapilandirilmamissa gondermez, sadece bilgi verir.
Sir/anahtar asla loglanmaz; hata ciktilari redakte edilir.
"""
import os
import base64
import shutil
import subprocess
from pathlib import Path

_TIMEOUT = 45


def _root() -> Path:
    try:
        from config import CONFIG
        return Path(CONFIG.base_dir)
    except Exception:  # noqa: BLE001
        return Path.cwd()


def _cam_dir() -> Path:
    return _root() / "live" / "cam"


def _son_foto():
    """En yeni live/cam/los_*.jpg yolunu dondur, yoksa None."""
    cam = _cam_dir()
    if not cam.is_dir():
        return None
    fotos = sorted(cam.glob("los_*.jpg"), reverse=True)
    return fotos[0] if fotos else None


def _resolve(dosya: str):
    """Kullanici girdisini guvenli bir cam dosyasina cevir.
    Bos  -> son foto. Sadece dosya adi -> cam/<ad>. Gezinme (/, ..) reddedilir.
    (yol, hata) dondurur; biri None."""
    dosya = (dosya or "").strip()
    if not dosya:
        p = _son_foto()
        return (p, None) if p else (None, "henuz foto yok (once telefon_kamera_yayinla / webten cek)")
    ad = os.path.basename(dosya)
    if ad != dosya or "/" in dosya or ".." in dosya:
        return None, "gecersiz dosya adi (sadece live/cam icindeki los_*.jpg)"
    if not (ad.startswith("los_") and ad.endswith(".jpg")):
        return None, "sadece los_*.jpg dosyalari"
    p = _cam_dir() / ad
    return (p, None) if p.exists() else (None, f"dosya yok: {ad}")


def _redact(s: str) -> str:
    try:
        from agent import livesync
        return livesync._redact(str(s))
    except Exception:  # noqa: BLE001
        return str(s)


# --------------------------------------------------------------------------- OCR
def _ocr(yol) -> str:
    """OCR cekirdegi — herhangi bir goruntu YOLU icin tesseract. (ekran/goru ortak kullanir.)"""
    if not shutil.which("tesseract"):
        return ("tesseract yok — OCR icin: pkg install tesseract tesseract-data-tur "
                "(Termux) ya da apt install tesseract-ocr tesseract-ocr-tur")
    lang = "eng"            # mevcut dilleri tespit et; tur varsa tur+eng
    try:
        r = subprocess.run(["tesseract", "--list-langs"], capture_output=True,
                           text=True, timeout=10)
        if "tur" in (r.stdout or "").split():
            lang = "tur+eng"
    except Exception:  # noqa: BLE001
        pass
    try:
        r = subprocess.run(["tesseract", str(yol), "stdout", "-l", lang],
                           capture_output=True, text=True, timeout=_TIMEOUT)
    except subprocess.TimeoutExpired:
        return "OCR zaman asimi"
    except Exception as e:  # noqa: BLE001
        return "OCR hatasi: " + _redact(str(e))[:160]
    metin = (r.stdout or "").strip()
    if not metin:
        err = (r.stderr or "").strip()
        return "yazi bulunamadi" + (f" ({_redact(err)[:120]})" if err and r.returncode else "")
    return metin


def goru_oku(dosya: str = "") -> str:
    """Goruntudeki yaziyi oku (OCR, tesseract). dosya bos ise son cekilen fotoyu kullanir.
    Cevrimdisi calisir, disari veri gondermez. Ornek: goru_oku() / goru_oku('los_123.jpg')."""
    yol, hata = _resolve(dosya)
    if hata:
        return hata
    return _ocr(yol)


# ------------------------------------------------------------------------ Vision
def _vision_cfg():
    """Vision endpoint yapilandirmasi (LOS_VISION_* oncelik, yoksa LOS_OPENAI_*).
    (base, model, key, header) ya da None (yapilandirilmamis)."""
    if os.environ.get("LOS_VISION", "1") == "0":
        return None
    base = (os.environ.get("LOS_VISION_BASE_URL") or os.environ.get("LOS_OPENAI_BASE_URL") or "").strip().rstrip("/")
    model = (os.environ.get("LOS_VISION_MODEL") or os.environ.get("LOS_OPENAI_MODEL") or "").strip()
    if not base or not model:
        return None
    key = (os.environ.get("LOS_VISION_API_KEY") or os.environ.get("LOS_OPENAI_API_KEY") or "").strip()
    header = (os.environ.get("LOS_VISION_API_KEY_HEADER")
              or os.environ.get("LOS_OPENAI_API_KEY_HEADER") or "Authorization").strip()
    return base, model, key, header


def _anlat(yol, soru: str = "") -> str:
    """Vision cekirdegi — herhangi bir goruntu YOLU icin anlatma. (ekran/goru ortak kullanir.)"""
    cfg = _vision_cfg()
    if not cfg:
        return ("vision modeli yapilandirilmamis. OpenAI-uyumlu bir vision modeli icin: "
                "LOS_VISION_BASE_URL (or. https://api.openai.com/v1), LOS_VISION_MODEL "
                "(or. gpt-4o-mini), LOS_VISION_API_KEY ayarla. Bu goruntuyu o API'ye gonderir. "
                "Yazi icin cevrimdisi goru_oku() kullanilabilir.")
    base, model, key, header = cfg
    try:
        data = yol.read_bytes()
    except Exception as e:  # noqa: BLE001
        return "foto okunamadi: " + _redact(str(e))[:120]
    if not data:
        return "foto bos (0 bayt)"
    b64 = base64.b64encode(data).decode()
    istek = (soru or "").strip() or "Bu goruntude ne var? Kisa, net Turkce anlat: sahne, nesneler, varsa yazi."
    body = {
        "model": model,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": istek},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ],
        }],
        "max_tokens": 500,
        "stream": False,
    }
    headers = {"Content-Type": "application/json"}
    if key:
        headers[header] = key if header.lower() != "authorization" else f"Bearer {key}"
    try:
        import httpx
        r = httpx.post(f"{base}/chat/completions", json=body, headers=headers, timeout=_TIMEOUT)
        r.raise_for_status()
        j = r.json()
    except Exception as e:  # noqa: BLE001
        return "vision cagrisi basarisiz: " + _redact(str(e))[:180]
    try:
        msg = j["choices"][0]["message"]["content"]
        if isinstance(msg, list):  # bazi saglayicilar parca listesi doner
            msg = " ".join(p.get("text", "") for p in msg if isinstance(p, dict))
        msg = (msg or "").strip()
    except Exception:  # noqa: BLE001
        return "vision yaniti coZumlenemedi: " + _redact(str(j))[:160]
    return msg or "(bos yanit)"


def goru_anlat(dosya: str = "", soru: str = "") -> str:
    """Goruntuyu anlat (vision modeli). dosya bos ise son fotoyu kullanir. soru verilirse
    o soruya gore cevaplar (orn. 'kac kisi var?'). GIZLILIK: goruntuyu yapilandirilmis vision
    API'sine GONDERIR; bu yuzden yalniz LOS_VISION_* / LOS_OPENAI_* ayarliysa calisir."""
    yol, hata = _resolve(dosya)
    if hata:
        return hata
    return _anlat(yol, soru)


def goru_son() -> str:
    """Son cekilen fotoyu hem anlat (vision, ayarliysa) hem oku (OCR). Ozet metin dondur."""
    p = _son_foto()
    if not p:
        return "henuz foto yok"
    anlat = goru_anlat("")
    oku = goru_oku("")
    parts = [f"foto: live/cam/{p.name}"]
    parts.append("GORU (anlat): " + anlat)
    if oku and oku != "yazi bulunamadi":
        parts.append("YAZI (OCR): " + oku)
    else:
        parts.append("YAZI (OCR): yazi bulunamadi")
    return "\n".join(parts)
