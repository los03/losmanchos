"""Ortam & yetenek sondası — ajan nerede çalışıyorsa oradaki yetenekleri FARK EDER.

Vizyon: GitHub (Actions) kontrol merkezi; Termux/sandbox/web erişim yüzeyleri. Kod
hangi ortamda koşarsa koşsun `probe()` o ortamın: yerini (venue), hangi araçların/
API'lerin/aygıtların açık olduğunu ve hangi yetkilerin (token VARLIĞI — DEĞERİ asla)
bulunduğunu çıkarır. Böylece ajan "şu an burada neyi yapabilirim" bilgisine sahip olur
ve araçlar var olan yeteneğe göre çalışır. Sır değeri OKUNMAZ/loglanmaz; canlı ağ
soketi açılmaz (yalnız env işaretleri) — hızlı, yan etkisiz, her hatada zarif düşer.
"""
import os
import shutil
import time
from glob import glob
from pathlib import Path

# Termux-api alt komutları (telefon kontrolü: bildirim/sensör/pano/kamera/ses...)
_TERMUX = ("termux-notification", "termux-battery-status", "termux-clipboard-get",
           "termux-clipboard-set", "termux-toast", "termux-vibrate", "termux-tts-speak",
           "termux-torch", "termux-location", "termux-camera-info", "termux-sms-list",
           "termux-wifi-connectioninfo", "termux-wake-lock")
# İş-alanı ikilileri (RE/bug bounty + geliştirme)
_BINS = ("git", "python", "python3", "node", "npm", "pip", "docker", "gh", "curl",
         "jadx", "apktool", "aapt", "aapt2", "nmap", "ripgrep", "rg", "ffmpeg")
# Varlığı bakılan gizli/yetki env'leri (yalnız VAR/YOK — değer asla okunmaz)
_SECRET_ENVS = ("GH_TOKEN", "GITHUB_TOKEN", "DEEPSEEK_TOKEN", "DEEPSEEK_API_KEY",
                "LOS_OPENAI_API_KEY", "ANTHROPIC_API_KEY", "KAGGLE_KEY")


def venue() -> str:
    """Çalışılan yer: termux | github-actions | sandbox | linux | <sistem>."""
    env = os.environ
    if env.get("GITHUB_ACTIONS") == "true" or env.get("CI") == "true" and env.get("GITHUB_RUN_ID"):
        return "github-actions"
    if "com.termux" in env.get("PREFIX", "") or Path("/data/data/com.termux").exists():
        return "termux"
    if Path(os.path.expanduser("~/.ccr/ca-bundle.crt")).exists():
        return "sandbox"          # Claude Code bulut sandbox'ı (agent-proxy işareti)
    import platform
    return "linux" if platform.system() == "Linux" else platform.system().lower()


def _has(name) -> bool:
    return shutil.which(name) is not None


def _termux_caps() -> dict:
    """termux-api alt komutları: hangi telefon yetenekleri AÇIK."""
    out = {}
    for b in _TERMUX:
        if _has(b):
            out[b.replace("termux-", "")] = True
    return out


def _devices() -> dict:
    """Aygıtlar: kamera (görme), ses, giriş — dosya sistemi işaretlerinden."""
    d = {}
    cams = glob("/dev/video*")
    if cams or _has("termux-camera-info"):
        d["kamera"] = cams or "termux-camera-info"     # 'görme' edinilebilir
    if glob("/dev/snd/*") or _has("termux-microphone-record"):
        d["ses"] = True
    return d


def _network() -> dict:
    """Ağ işaretleri (canlı soket AÇMADAN): proxy var mı, hangi erişim beklenir."""
    env = os.environ
    proxied = bool(env.get("HTTPS_PROXY") or env.get("https_proxy"))
    v = venue()
    reach = {"github-actions": "açık (internet + sırlar)",
             "termux": "açık (telefon ağı)",
             "sandbox": "allowlist (paket depoları + GitHub)"}.get(v, "bilinmiyor")
    return {"proxy": proxied, "beklenen_erisim": reach}


def _permissions() -> dict:
    """Yetkiler: hangi sır env'i VAR (değer OKUNMAZ) + yazılabilir kök."""
    secrets = sorted(k for k in _SECRET_ENVS if os.environ.get(k, "").strip())
    root = os.environ.get("LOS_BASE_DIR") or os.getcwd()
    return {"sir_env_var": secrets, "yazilabilir_kok": os.access(root, os.W_OK)}


# Masaüstü/otomasyon tarayıcıları (varsa 'kullanmayı öğrenir')
_BROWSERS = ("chromium", "chromium-browser", "google-chrome", "chrome", "firefox")


def _venue_root() -> Path:
    return Path(os.environ.get("LOS_BASE_DIR") or Path(__file__).resolve().parent.parent)


def _disdunya() -> dict:
    """Dış dünya erişimi: web okuma (web_getir), tarayıcı, telefon tarayıcısı, MCP sunucuları.
    'Bir tarayıcı/ağ içindeyse hemen kullanmasını öğrensin' vizyonunun sondası."""
    d = {}
    try:
        import httpx  # noqa: F401
        d["web_getir"] = "httpx"
    except ImportError:
        if _has("curl"):
            d["web_getir"] = "curl"
    br = [b for b in _BROWSERS if _has(b)]
    for mod in ("playwright", "selenium"):
        try:
            __import__(mod)
            br.append(mod)
        except Exception:  # noqa: BLE001
            pass
    if _has("termux-open-url"):
        br.append("termux-open-url")       # telefonun tarayıcısında aç
    if br:
        d["tarayici"] = br
    try:
        import json
        cfg = json.loads((_venue_root() / "mcp.json").read_text())
        srv = sorted((cfg.get("servers") or {}).keys())
        if srv:
            d["mcp"] = srv
    except Exception:  # noqa: BLE001
        pass
    return d


def probe(live: bool = False) -> dict:
    """Ortamın tam yetenek haritası. live=False: yan etkisiz (varsayılan)."""
    try:
        bins = sorted({b for b in _BINS if _has(b)})
        return {
            "venue": venue(),
            "bins": bins,
            "termux": _termux_caps(),
            "aygitlar": _devices(),
            "disdunya": _disdunya(),
            "ag": _network(),
            "yetki": _permissions(),
            "ts": time.strftime("%FT%TZ", time.gmtime()),
        }
    except Exception as e:  # noqa: BLE001 — sonda asla çökmemeli
        return {"venue": "?", "hata": str(e)[:120], "ts": time.strftime("%FT%TZ", time.gmtime())}


def summary(p: dict = None) -> str:
    """Prompt/UI için tek satırlık insanca özet (sır DEĞERİ yok)."""
    p = p or probe()
    parts = [f"yer={p.get('venue', '?')}"]
    tx = p.get("termux") or {}
    if tx:
        parts.append("telefon:" + ",".join(sorted(tx)[:6]))
    dv = p.get("aygitlar") or {}
    if dv:
        parts.append("aygıt:" + ",".join(sorted(dv)))
    dd = p.get("disdunya") or {}
    if dd:
        bits = []
        if dd.get("web_getir"):
            bits.append("web")
        if dd.get("tarayici"):
            bits.append("tarayıcı")
        if dd.get("mcp"):
            bits.append("mcp:" + ",".join(dd["mcp"][:3]))
        if bits:
            parts.append("dışdünya:" + ",".join(bits))
    ag = p.get("ag") or {}
    if ag:
        parts.append("ağ:" + str(ag.get("beklenen_erisim", "?")))
    yk = (p.get("yetki") or {}).get("sir_env_var") or []
    if yk:
        parts.append("sır:" + ",".join(yk))
    return " | ".join(parts)
