"""Gercek tarayici gezintisi — ajan bir tarayicida GEZINIR (ekran goruntusu/OCR degil).

Playwright ile kalici oturumlu (login'ler kalir) bir tarayici surer: sayfaya gider,
render edilmis (JS calismis) icerigi OKUR, baglantiya/butona TIKLAR, forma YAZAR. Boylece
ajan giris yapmis gibi gezinir — statik fetch'in goremedigi sayfalari da gezebilir.

  tarayici_git(url)        : sayfaya git, render edilmis metni dondur
  tarayici_bak()           : su anki sayfanin url + basligi + gorunur metni (eylemden sonra tekrar oku)
  tarayici_tikla(metin)    : gorunur metne/role gore baglanti/buton tikla, sonucu oku
  tarayici_yaz(alan, metin): bir girdi alanina yaz (etiket/placeholder/ad ile), sonucu oku
  tarayici_kapat()         : oturumu kapat

Nerede calisir: bir tarayici + playwright olan ortamda (GitHub Actions, masaustu, sandbox).
Yoksa kurulum yolunu soyler (cokmez). Oturum TEK ve sureklidir (modul-duzeyi), ayni oturumda
yapilan cagrilar ayni sayfada birikir.

GIZLILIK: profil (cerez/oturum = sir) yalniz yerelde live/tarayici_profil/ altinda tutulur,
.gitignore'da — PUSH EDILMEZ. Sadece http/https; dahili/ozel adresler SSRF korumasiyla reddedilir.
"""
import os
from pathlib import Path

_MAX = 4000
_S = {"pw": None, "ctx": None, "page": None}   # tek canli oturum


def _redact(s: str) -> str:
    try:
        from agent import livesync
        return livesync._redact(str(s))
    except Exception:  # noqa: BLE001
        return str(s)


def _guard(url: str):
    """URL guvenligi — tools.web._guard'i yeniden kullan (http/https + SSRF)."""
    from tools.web import _guard as g
    return g(url)


def _profil() -> str:
    try:
        from config import CONFIG
        root = Path(CONFIG.base_dir)
    except Exception:  # noqa: BLE001
        root = Path.cwd()
    d = root / "live" / "tarayici_profil"
    d.mkdir(parents=True, exist_ok=True)
    return str(d)


def _sistem_chromium():
    """Sistemde kurulu bir chromium/chrome yolu (Termux: pkg install chromium)."""
    import shutil
    for b in ("chromium", "chromium-browser", "google-chrome", "chrome", "chrome-browser"):
        p = shutil.which(b)
        if p:
            return p
    return None


def _ensure():
    """Canli sayfayi dondur (gerekirse tarayiciyi baslat). (page, None) ya da (None, hata).
    Termux uyumu: PLAYWRIGHT_NODEJS_PATH bos ise sistem node'unu, chromium indirilmemisse
    sistem chromium'unu (pkg install chromium) kullanir."""
    if _S["page"] is not None:
        return _S["page"], None
    import shutil
    # Playwright Android'i (Termux) kutuphane seviyesinde reddeder ("Unsupported platform: android").
    # Node+chromium kurulu olsa da calismaz; bayrak cozmez. Net mesaj ver, cirkin stack trace olmasin.
    _android = ("com.termux" in os.environ.get("PREFIX", "")
                or os.path.isdir("/data/data/com.termux"))
    if _android and os.environ.get("LOS_BROWSER_FORCE", "0") != "1":
        return None, ("Playwright Android'i (Termux) desteklemiyor ('Unsupported platform: android') — "
                      "node+chromium kurulu olsa da calismaz. Gercek tarayici gezintisi GitHub "
                      "Actions/masaustu/sandbox'ta yapilir. Termux'ta sayfa okumak icin web_getir, "
                      "acmak icin web_ac var. (Selenium+chromedriver denenirse LOS_BROWSER_FORCE=1 ile acilabilir.)")
    # Playwright surucusu node ister; pip wheel'i node getirmezse sistem node'unu goster
    if not os.environ.get("PLAYWRIGHT_NODEJS_PATH"):
        node = shutil.which("node") or shutil.which("nodejs")
        if node:
            os.environ["PLAYWRIGHT_NODEJS_PATH"] = node
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, ("playwright yok — gercek tarayici gezintisi icin: "
                      "pip install playwright && playwright install chromium. "
                      "Termux (node+chromium): pkg install nodejs chromium && pip install playwright. "
                      "GitHub Actions/masaustu/sandbox'ta kolaydir. Icerik okumak icin web_getir var.")
    headless = os.environ.get("LOS_BROWSER_HEADLESS", "1") != "0"
    exe = _sistem_chromium()        # varsa Playwright'in indirdigi yerine sistem chromium'u
    try:
        pw = sync_playwright().start()
    except Exception as e:  # noqa: BLE001
        ek = " (Termux: pkg install nodejs; PLAYWRIGHT_NODEJS_PATH sistem node'una isaret etmeli)" \
            if "node" in str(e).lower() else ""
        return None, "playwright surucusu baslatilamadi: " + _redact(str(e))[:170] + ek
    # --no-sandbox: rootsuz Termux / headless sunucu / CI'da chromium aksi halde acilmaz
    kw = {"headless": headless, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if exe:
        kw["executable_path"] = exe
    try:
        ctx = pw.chromium.launch_persistent_context(_profil(), **kw)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _S.update(pw=pw, ctx=ctx, page=page)
        return page, None
    except Exception as e:  # noqa: BLE001
        try:
            pw.stop()
        except Exception:  # noqa: BLE001
            pass
        oneri = "" if exe else (" (chromium indirilmemis olabilir: 'playwright install chromium' "
                                "ya da Termux'ta 'pkg install chromium')")
        return None, "tarayici baslatilamadi: " + _redact(str(e))[:170] + oneri


def _durum(page) -> str:
    """Su anki sayfanin url + baslik + gorunur metni (kirpilmis)."""
    try:
        url = page.url
        baslik = page.title()
        try:
            metin = page.inner_text("body")
        except Exception:  # noqa: BLE001
            metin = page.content()
        metin = " ".join((metin or "").split())
    except Exception as e:  # noqa: BLE001
        return "sayfa okunamadi: " + _redact(str(e))[:140]
    ozet = metin[:_MAX] + ("…(kirpildi)" if len(metin) > _MAX else "")
    return f"[{url}] {baslik}\n{ozet}"


def tarayici_git(url: str) -> str:
    """Tarayicida bir URL'ye git ve render edilmis (JS calismis) icerigi dondur. Oturum sureklidir;
    sonraki tikla/yaz cagrilari ayni sayfada devam eder. Ornek: tarayici_git('https://example.com')."""
    u, hata = _guard(url)
    if hata:
        return hata
    page, hata = _ensure()
    if hata:
        return hata
    try:
        page.goto(u, wait_until="domcontentloaded", timeout=30000)
    except Exception as e:  # noqa: BLE001
        return "gidilemedi: " + _redact(str(e))[:160]
    # SPA/dinamik sayfalarda (uçuş/fiyat/SPA) içerik JS ile domcontentloaded SONRASI
    # dolar; ağ durulana dek best-effort bekle ki fiyat/sonuç render metnine girsin.
    # Durulmazsa (sürekli poll eden sayfa) sessizce eldeki render'la devam et.
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:  # noqa: BLE001
        pass
    return _durum(page)


def tarayici_bak() -> str:
    """Acik oturumda su anki sayfayi yeniden oku (url + baslik + gorunur metin). Eylemden sonra kullan."""
    if _S["page"] is None:
        return "acik tarayici oturumu yok — once tarayici_git(url)"
    return _durum(_S["page"])


def tarayici_tikla(metin: str) -> str:
    """Gorunur METNE (ya da role) gore bir baglanti/butona tikla, ardindan sayfayi oku.
    Ornek: tarayici_tikla('Giris yap') / tarayici_tikla('Sonraki')."""
    if _S["page"] is None:
        return "acik oturum yok — once tarayici_git(url)"
    page = _S["page"]
    metin = (metin or "").strip()
    if not metin:
        return "tiklanacak metin bos"
    try:
        loc = page.get_by_role("link", name=metin)
        if loc.count() == 0:
            loc = page.get_by_role("button", name=metin)
        if loc.count() == 0:
            loc = page.get_by_text(metin, exact=False)
        if loc.count() == 0:
            return f"'{metin}' sayfada bulunamadi"
        loc.first.click(timeout=15000)
        page.wait_for_load_state("domcontentloaded", timeout=20000)
    except Exception as e:  # noqa: BLE001
        return "tiklanamadi: " + _redact(str(e))[:160]
    return _durum(page)


def tarayici_yaz(alan: str, metin: str) -> str:
    """Bir girdi alanina yaz (etiket/placeholder/ad/CSS ile bul), ardindan sayfayi oku.
    Ornek: tarayici_yaz('Kullanici adi', 'otto') / tarayici_yaz('#q', 'losmanchos')."""
    if _S["page"] is None:
        return "acik oturum yok — once tarayici_git(url)"
    page = _S["page"]
    alan = (alan or "").strip()
    try:
        loc = None
        for bul in (lambda: page.get_by_label(alan),
                    lambda: page.get_by_placeholder(alan),
                    lambda: page.locator(alan)):      # CSS/ad secici
            try:
                c = bul()
                if c.count() > 0:
                    loc = c
                    break
            except Exception:  # noqa: BLE001
                continue
        if loc is None:
            return f"'{alan}' girdi alani bulunamadi"
        loc.first.fill(str(metin), timeout=15000)
    except Exception as e:  # noqa: BLE001
        return "yazilamadi: " + _redact(str(e))[:160]
    return f"'{alan}' alanina yazildi. " + _durum(page)


def tarayici_giris(site: str = "") -> str:
    """Kayitli kimlikle bir siteye GIRIS yap (giris-arkasi bilgiye ulasmak icin). Oturum kalicidir;
    sonraki tarayici_git cagrilari girisli devam eder. Kimlik yoksa nasil eklenecegini soyler.
    Ornek: tarayici_giris('ornek.com'). Once ilgili sitenin giris sayfasina gidilir."""
    try:
        from agent import sitelogin
        from config import CONFIG
    except Exception as e:  # noqa: BLE001
        return "sitelogin yuklenemedi: " + str(e)[:120]
    dom = sitelogin._norm_domain(site)
    c = sitelogin.al(dom, base=CONFIG.base_dir) if dom else None
    if not c:
        return (f"'{dom or site}' icin kayitli giris yok. Parolayi sohbete YAZMA; sunu calistir: "
                f"python -m agent.sitelogin ekle {dom or '<site>'} <kullanici> <parola>")
    page, hata = _ensure()
    if hata:
        return hata
    # giris sayfasina git (login_url varsa ona, yoksa alan adinin kokune)
    login_url = c.get("login_url") or ("https://" + dom + "/login")
    try:
        u, g = _guard(login_url)
        if not g:
            page.goto(u, wait_until="domcontentloaded", timeout=30000)
    except Exception:  # noqa: BLE001 — giris sayfasi acilmazsa mevcut sayfada dene
        pass
    r = sitelogin.giris_yap(dom, page, base=CONFIG.base_dir)
    if not r.get("ok"):
        return "giris yapilamadi: " + str(r.get("error", "?"))[:160]
    return f"'{dom}' sitesine giris yapildi ({r.get('kullanici','')}). " + _durum(page)


def tarayici_kapat() -> str:
    """Acik tarayici oturumunu kapat (profil/cerezler yerelde kalir)."""
    try:
        if _S["ctx"]:
            _S["ctx"].close()
        if _S["pw"]:
            _S["pw"].stop()
    except Exception:  # noqa: BLE001
        pass
    _S.update(pw=None, ctx=None, page=None)
    return "tarayici kapatildi"
