"""agent.sitelogin — ajan İNTERNET'teki sitelere giriş yapıp giriş-arkası bilgiye ulaşsın.

Sorun: bazı siteler (ör. hesap/panel) giriş ister; giriş olmadan bilgi gelmez.
Çözüm: kullanıcının verdiği site kimlikleri `state/site_creds.json`'da saklanır
(gitignore, 0600 — git'e/loga GİRMEZ), ajan tarayıcıda bu kimlikle giriş yapar.
Tarayıcı kalıcı profil kullandığından oturum sonraki çalışmalarda da korunur.

Parola asla loglanmaz/commit'lenmez. Tarayıcı işi çağrı anında enjekte edilen
`page` ile yapılır (test edilebilir; gerçek Playwright Termux/Actions'ta).
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from urllib.parse import urlparse

log = logging.getLogger("sitelogin")

# Giriş-duvarı ipuçları (sayfa metni / URL): bunlardan biri varsa "giriş gerekiyor" say.
_WALL_URL = re.compile(r"/(login|signin|sign-in|giris|oturum|auth|account/login)\b", re.I)
_WALL_TXT = re.compile(r"\b(sign in|log ?in|giri[sş] yap|oturum a[çc]|parolan[ıi]z[ıi]|"
                       r"please log in|l[üu]tfen giri[sş]|hesab[ıi]n[ıi]za giri[sş])\b", re.I)


# CAPTCHA / 2FA ipuçları. NOT: bunları OTOMATİK ÇÖZMEYİZ (bot korumasını aşmak olur).
# Yalnız FARK EDİP kullanıcıya devrederiz (görünür tarayıcıda insan çözer).
_CAPTCHA_TXT = re.compile(r"(recaptcha|hcaptcha|cf-turnstile|cloudflare|captcha|"
                          r"i'?m not a robot|robot de[ğg]ilim|do[ğg]rulama kodu|verify you are human|"
                          r"g-recaptcha|güvenlik do[ğg]rulamas|iki a[şs]amal|2fa|otp|do[ğg]rulama kodu)", re.I)
_CAPTCHA_SEL = ("iframe[src*=recaptcha]", "iframe[src*=hcaptcha]", ".g-recaptcha",
                ".h-captcha", "div[class*=captcha i]", "iframe[title*=captcha i]")


def captcha_var_mi(icerik: str = "", sayfa=None) -> bool:
    """Sayfada CAPTCHA/insan-doğrulama/2FA var mı? (çözmek için DEĞİL — kullanıcıya devretmek için)."""
    if icerik and _CAPTCHA_TXT.search(icerik):
        return True
    if sayfa is not None:
        for sel in _CAPTCHA_SEL:
            try:
                if sayfa.locator(sel).count() > 0:
                    return True
            except Exception:
                continue
    return False


def _norm_domain(s: str) -> str:
    """URL ya da alan adını küçük-harf, 'www.' atılmış ana alana indir."""
    s = (s or "").strip().lower()
    if "://" in s:
        s = urlparse(s).netloc or s
    s = s.split("/")[0].split("@")[-1].split(":")[0]
    if s.startswith("www."):
        s = s[4:]
    return s


def _path(base=None) -> Path:
    if base is None:
        base = Path(__file__).resolve().parent.parent
    return Path(base) / "state" / "site_creds.json"


def _load(base=None) -> dict:
    try:
        f = _path(base)
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {}


def _save(d: dict, base=None) -> None:
    f = _path(base)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(f, 0o600)
    except Exception:
        pass


def ekle(site: str, kullanici: str, parola: str, login_url: str = "", base=None) -> dict:
    """Bir site için giriş kimliği kaydet (ör. ekle('ornek.com','ad','parola'))."""
    dom = _norm_domain(site)
    if not dom or "." not in dom:
        return {"ok": False, "error": "geçerli bir site/alan adı ver"}
    if not kullanici or not parola:
        return {"ok": False, "error": "kullanıcı ve parola gerekli"}
    d = _load(base)
    d[dom] = {"kullanici": str(kullanici), "parola": str(parola), "login_url": str(login_url or "")}
    _save(d, base)
    return {"ok": True, "site": dom}


def sil(site: str, base=None) -> dict:
    dom = _norm_domain(site)
    d = _load(base)
    if dom in d:
        del d[dom]
        _save(d, base)
        return {"ok": True, "site": dom}
    return {"ok": False, "error": "kayıt yok"}


def var_mi(site: str, base=None) -> bool:
    return _norm_domain(site) in _load(base)


def al(site: str, base=None) -> dict | None:
    return _load(base).get(_norm_domain(site))


def listele(base=None) -> list:
    """Kayıtlı siteler — YALNIZ alan adı + kullanıcı (parola DÖNMEZ)."""
    return [{"site": k, "kullanici": v.get("kullanici", "")} for k, v in sorted(_load(base).items())]


def giris_duvari_mi(icerik: str = "", url: str = "", sayfa=None) -> bool:
    """Sayfa giriş istiyor mu? URL/metin ipuçları + (varsa) parola alanı varlığı."""
    if url and _WALL_URL.search(url):
        return True
    if icerik and _WALL_TXT.search(icerik):
        # içerikte parola alanı da varsa daha kesin; yoksa yine ipucu say
        return True
    if sayfa is not None:
        try:
            loc = sayfa.locator("input[type=password]")
            if loc.count() > 0:
                return True
        except Exception:
            pass
    return False


# Heuristik form seçicileri (çoğu site çalışır; özel site için login_url + sonra elle doldurma).
_USER_SEL = ("input[type=email]", "input[name*=user i]", "input[name*=email i]",
             "input[id*=user i]", "input[id*=email i]", "input[type=text]")
_SUBMIT_SEL = ("button[type=submit]", "input[type=submit]",
               "button:has-text('Giriş')", "button:has-text('Giris')",
               "button:has-text('Sign in')", "button:has-text('Log in')",
               "button:has-text('Oturum')")


def giris_yap(site: str, sayfa, base=None, creds=None) -> dict:
    """Verilen tarayıcı SAYFASINDA stored kimlikle giriş dene (heuristik form doldurma).

    Çağıran önce sayfayı giriş ekranına götürür (login_url ya da ana sayfa).
    Dönen: {"ok": bool, ...}. Parola sonuçta/loglamada YER ALMAZ.
    """
    dom = _norm_domain(site)
    c = creds or al(dom, base)
    if not c:
        return {"ok": False, "error": "bu site için kayıtlı giriş yok", "ihtiyac": dom}
    user, pw = c.get("kullanici", ""), c.get("parola", "")
    try:
        # parola alanı
        pwf = sayfa.locator("input[type=password]").first
        pwf.fill(pw, timeout=15000)
        # kullanıcı alanı (ilk uyan seçici)
        for sel in _USER_SEL:
            loc = sayfa.locator(sel)
            try:
                if loc.count() > 0:
                    loc.first.fill(user, timeout=8000)
                    break
            except Exception:
                continue
        # gönder
        for sel in _SUBMIT_SEL:
            loc = sayfa.locator(sel)
            try:
                if loc.count() > 0:
                    loc.first.click(timeout=10000)
                    break
            except Exception:
                continue
        try:
            sayfa.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass
        return {"ok": True, "site": dom, "kullanici": user}
    except Exception as e:  # noqa: BLE001 — parola sızmasın diye mesajı kısa tut
        return {"ok": False, "site": dom, "error": "giriş denemesi başarısız: " + str(e)[:80]}


def _cli(argv=None):
    """python -m agent.sitelogin ekle <site> <kullanıcı> <parola> [login_url]
       python -m agent.sitelogin liste | sil <site>
    Parolayı sohbete değil buraya yaz (LLM'e/loga gitmez)."""
    import sys
    a = list(argv if argv is not None else sys.argv[1:])
    cmd = a[0] if a else "liste"
    if cmd == "ekle" and len(a) >= 4:
        r = ekle(a[1], a[2], a[3], a[4] if len(a) > 4 else "")
        print("✓ eklendi: " + r["site"] if r.get("ok") else "✗ " + r.get("error", "hata"))
    elif cmd == "sil" and len(a) >= 2:
        r = sil(a[1])
        print("✓ silindi" if r.get("ok") else "✗ " + r.get("error", "hata"))
    elif cmd == "liste":
        rows = listele()
        print("Kayıtlı site girişleri (parola gösterilmez):")
        for x in rows:
            print(f"  - {x['site']}  (kullanıcı: {x['kullanici']})")
        if not rows:
            print("  (yok)  ekle: python -m agent.sitelogin ekle <site> <kullanıcı> <parola>")
    else:
        print(_cli.__doc__)


if __name__ == "__main__":
    _cli()
