"""Web erisimi — ajan bulundugu ortamda internete DOKUNUR (ortamin sundugu kadar).

Vizyon: 'bir tarayici/ag icindeyse hemen kullanmasini ogrensin'. ortam.probe() dis-dunya
erisimini (web_getir, tarayici, termux-open-url) FARK eder; bu modul onu KULLANILIR araca cevirir.

  web_getir(url)  : sayfayi cek, HTML'i sade metne cevir (bagimsiz, httpx varsa). Ajan 'okur'.
  web_baslik(url) : hafif onizleme — <title> + aciklama (meta description).
  web_ac(url)     : Termux'ta telefonun tarayicisinda ac (termux-open-url). GUI yoksa nazik.

GUVENLIK: sadece http/https; loopback & ozel/dahili IP'ler reddedilir (SSRF) —
LOS_WEB_ALLOW_LOCAL=1 ile acilir. Cikti kirpilir ve redakte edilir. Yan etki yok (web_ac haric).
"""
import html
import os
import re
import shutil
import subprocess
import urllib.parse as _urlparse

_TIMEOUT = 20
_MAX = 200_000          # ham indirme tavani (bayt)


def _redact(s: str) -> str:
    try:
        from agent import livesync
        return livesync._redact(str(s))
    except Exception:  # noqa: BLE001
        return str(s)


def _guard(url: str):
    """URL guvenli mi? (ok, hata). http/https + ozel/loopback IP reddi (SSRF)."""
    url = (url or "").strip()
    if not url:
        return None, "url bos"
    if "://" not in url:
        url = "https://" + url
    p = _urlparse.urlparse(url)
    if p.scheme not in ("http", "https"):
        return None, f"sadece http/https (verilen: {p.scheme or '?'})"
    host = p.hostname or ""
    if not host:
        return None, "gecersiz url (host yok)"
    if os.environ.get("LOS_WEB_ALLOW_LOCAL", "0") != "1":
        import ipaddress
        import socket
        try:
            infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == "https" else 80))
            for *_, sa in infos:
                ip = ipaddress.ip_address(sa[0])
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                    return None, f"dahili/ozel adres reddedildi (SSRF): {host} -> {ip}"
        except socket.gaierror:
            return None, f"ad cozulemedi: {host}"
        except Exception as e:  # noqa: BLE001
            return None, "adres denetimi hatasi: " + _redact(str(e))[:80]
    return url, None


def _html2metin(h: str) -> str:
    """Bagimsiz HTML -> sade metin: script/style at, etiket sil, bosluk topla."""
    h = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)<(br|/p|/div|/li|/h[1-6]|/tr)\s*/?>", "\n", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    h = html.unescape(h)
    h = re.sub(r"[ \t\f\v]+", " ", h)
    h = re.sub(r"\n\s*\n\s*\n+", "\n\n", h)
    return h.strip()


def _cek(url: str):
    """(metin_ham, hata). httpx ile GET; guvenli kirpma."""
    try:
        import httpx
    except ImportError:
        if shutil.which("curl"):
            try:
                r = subprocess.run(["curl", "-sL", "--max-time", str(_TIMEOUT),
                                    "--max-filesize", str(_MAX), url],
                                   capture_output=True, text=True, timeout=_TIMEOUT + 5)
                return (r.stdout or "", None) if r.returncode == 0 else (None, (r.stderr or "curl hata")[:120])
            except Exception as e:  # noqa: BLE001
                return None, "curl: " + _redact(str(e))[:100]
        return None, "httpx/curl yok — web_getir bu ortamda calismaz"
    try:
        with httpx.Client(follow_redirects=True, timeout=_TIMEOUT,
                          headers={"User-Agent": "losmanchos/1.0"}) as c:
            r = c.get(url)
            r.raise_for_status()
            return r.text[:_MAX], None
    except Exception as e:  # noqa: BLE001
        return None, _redact(str(e))[:140]


def web_getir(url: str, en: int = 4000) -> str:
    """Web sayfasini cek ve sade metnini dondur (ajan 'okur'). en=metin karakter tavani.
    Ornek: web_getir('https://example.com'). Sadece http/https; dahili adresler reddedilir."""
    u, hata = _guard(url)
    if hata:
        return hata
    ham, hata = _cek(u)
    if hata:
        return "cekilemedi: " + hata
    metin = _html2metin(ham)
    if not metin:
        return "(bos/metin yok)"
    try:
        en = max(200, min(int(en), 20000))
    except (TypeError, ValueError):
        en = 4000
    return metin[:en] + ("\n…(kirpildi)" if len(metin) > en else "")


def web_baslik(url: str) -> str:
    """Hafif onizleme: sayfanin <title> + meta aciklamasi. Ornek: web_baslik('example.com')."""
    u, hata = _guard(url)
    if hata:
        return hata
    ham, hata = _cek(u)
    if hata:
        return "cekilemedi: " + hata
    t = re.search(r"(?is)<title[^>]*>(.*?)</title>", ham)
    d = re.search(r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', ham)
    baslik = html.unescape((t.group(1) if t else "").strip())[:200] or "(baslik yok)"
    aciklama = html.unescape((d.group(1) if d else "").strip())[:300]
    return baslik + (("\n" + aciklama) if aciklama else "")


def _ozet(url: str) -> str:
    """Acilan sayfanin kisa ozeti: baslik + ilk metin parcasi. Ajan 'ne actigini bilir'."""
    ham, hata = _cek(url)
    if hata:
        ipucu = " — giris/ozel sayfa olabilir; ekranda acildiysa 'ekran_oku' ile okuyabilirim" \
            if any(k in hata for k in ("404", "401", "403")) else ""
        return "(icerik okunamadi: " + hata + ipucu + ")"
    t = re.search(r"(?is)<title[^>]*>(.*?)</title>", ham)
    baslik = html.unescape((t.group(1) if t else "").strip())[:160]
    metin = _html2metin(ham)
    ozet = metin[:400] + ("…" if len(metin) > 400 else "")
    parts = []
    if baslik:
        parts.append("başlık: " + baslik)
    if ozet:
        parts.append("özet: " + ozet)
    return "\n".join(parts) or "(içerik boş)"


def web_ac(url: str, ozetle: bool = True) -> str:
    """URL'yi TELEFONUN tarayicisinda ac (Termux: termux-open-url) VE ne actigini ozetle.
    ozetle=True ise sayfayi cekip baslik + kisa ozet de dondur — boylece ajan actigi sayfayi
    BILIR (web_ac sadece acar, icerigi gormez; ozet bu farki kapatir). GUI yoksa nazikce bildirir.
    Ornek: web_ac('https://github.com/los03/losmanchos')."""
    u, hata = _guard(url)
    if hata:
        return hata
    if shutil.which("termux-open-url"):
        try:
            subprocess.run(["termux-open-url", u], capture_output=True, timeout=15)
            acildi = f"telefon tarayicisinda acildi: {u}"
        except Exception as e:  # noqa: BLE001
            acildi = "acilamadi: " + _redact(str(e))[:100]
    elif shutil.which("xdg-open"):
        try:
            subprocess.Popen(["xdg-open", u], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            acildi = f"tarayicida acildi: {u}"
        except Exception as e:  # noqa: BLE001
            acildi = "acilamadi: " + _redact(str(e))[:100]
    else:
        acildi = "bu ortamda gui/tarayici yok (acilamadi) — yine de icerigi okudum"
    if not ozetle:
        return acildi
    return acildi + "\n" + _ozet(u)
