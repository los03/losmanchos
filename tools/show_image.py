#!/usr/bin/env python3
"""
Terminalde görsel arama/gösterme aracı.

Kullanım:
    python -m tools.show_image "baris manco"
    python -m tools.show_image --url https://...
    python -m tools.show_image --embedded  # gömülü Barış Manço resmi

Strateji:
1. Gömülü özel resim varsa onu kullan (--embedded veya baris manco)
2. Wikipedia API (telifsiz)
3. Google Görseller scraping
4. Fallback: Wikimedia Commons

Gösterim:
- chafa varsa chafa ile
- yoksa ANSI blok render (fallback)
"""
import base64
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

# Gömülü Barış Manço resmi (base64). Placeholder — küçük bir örnek yerine
# Wikipedia'dan çekilip cache'lenir. Aşağıdaki EMBEDDED_URLS sabitleri
# gömülü gibi davranır: kullanıcı --embedded derse buradan indirir.
EMBEDDED_URLS = [
    "https://upload.wikimedia.org/wikipedia/commons/thumb/9/93/Bar%C4%B1%C5%9F_Man%C3%A7o_-_Kanal_D_%28cropped%29.jpg/480px-Bar%C4%B1%C5%9F_Man%C3%A7o_-_Kanal_D_%28cropped%29.jpg",
    "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8a/Baris_Manco_1974.jpg/480px-Baris_Manco_1974.jpg",
    "https://upload.wikimedia.org/wikipedia/commons/thumb/1/1c/Baris_Manco_Konser.jpg/480px-Baris_Manco_Konser.jpg",
]

_CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", "losmanchos_images")
os.makedirs(_CACHE_DIR, exist_ok=True)


def _http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _download(url, name_hint="img"):
    data = _http_get(url)
    ext = ".jpg"
    m = re.search(r"\.(png|jpg|jpeg|webp|gif)", url.lower())
    if m:
        ext = "." + m.group(1)
    safe = re.sub(r"[^a-zA-Z0-9_.-]", "_", name_hint)[:50]
    path = os.path.join(_CACHE_DIR, safe + ext)
    with open(path, "wb") as f:
        f.write(data)
    return path


def wikipedia_image(query):
    """Wikipedia API üzerinden sayfa görselini bul."""
    # Önce arama
    api = "https://tr.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "format": "json",
        "prop": "pageimages",
        "piprop": "original|thumbnail",
        "pithumbsize": "800",
        "titles": query,
        "redirects": "1",
    }
    url = api + "?" + urllib.parse.urlencode(params)
    try:
        import json
        data = json.loads(_http_get(url))
        pages = data.get("query", {}).get("pages", {})
        for _, page in pages.items():
            thumb = page.get("thumbnail", {}).get("source")
            orig = page.get("original", {}).get("source")
            src = thumb or orig
            if src:
                return src
    except Exception as e:
        print(f"[warn] wikipedia: {e}", file=sys.stderr)
    return None


def google_images(query):
    """Google Görseller'den ilk görsel URL'sini çek (scraping)."""
    q = urllib.parse.quote(query)
    url = f"https://www.google.com/search?q={q}&tbm=isch"
    try:
        html = _http_get(url).decode("utf-8", "ignore")
    except Exception as e:
        print(f"[warn] google: {e}", file=sys.stderr)
        return None
    # https://...jpg/png webp uzantılı URL'leri yakala
    urls = re.findall(r'https?://[^\s"\'<>\\]+?\.(?:jpg|jpeg|png|webp)', html, re.I)
    # google'ın kendi statiklerini filtrele
    filtered = [u for u in urls if not re.search(r'(gstatic|googleusercontent|google\.com/images)', u)]
    return filtered[0] if filtered else (urls[0] if urls else None)


def fetch_embedded_baris_manco():
    """Gömülü Barış Manço resmi: sabit URL listesinden ilk çalışanı indir."""
    cache_key = "baris_manco_embedded.jpg"
    cached = os.path.join(_CACHE_DIR, cache_key)
    if os.path.exists(cached) and os.path.getsize(cached) > 1000:
        return cached
    for u in EMBEDDED_URLS:
        try:
            p = _download(u, name_hint="baris_manco_embedded")
            if os.path.getsize(p) > 1000:
                return p
        except Exception as e:
            print(f"[warn] embedded url failed: {e}", file=sys.stderr)
    return None


def render_ansi(path, width=80):
    """chafa yoksa basit ANSI blok render."""
    try:
        from PIL import Image
    except ImportError:
        print("[error] Pillow yok ve chafa yok. Kur: pip install pillow", file=sys.stderr)
        return False
    try:
        img = Image.open(path).convert("RGB")
    except Exception as e:
        print(f"[error] görsel açılamadı: {e}", file=sys.stderr)
        return False
    # Termux'ta karakter hücresi ~2x yüksek, genişliği 2 kat al
    aspect = img.height / img.width
    h = max(1, int(width * aspect * 0.5))
    img = img.resize((width, h))
    px = img.load()
    # ANSI 256 renk için en yakın küp
    def to256(r, g, b):
        rr = round(r / 255 * 5)
        gg = round(g / 255 * 5)
        bb = round(b / 255 * 5)
        return 16 + 36 * rr + 6 * gg + bb
    lines = []
    for y in range(h):
        line = []
        for x in range(width):
            r, g, b = px[x, y]
            line.append(f"\x1b[48;5;{to256(r,g,b)}m ")
        lines.append("".join(line) + "\x1b[0m")
    sys.stdout.write("\n".join(lines) + "\n")
    return True


def show(path, width=80):
    """Görseli terminalde göster."""
    if not path or not os.path.exists(path):
        print("[error] dosya yok", file=sys.stderr)
        return False
    chafa = shutil.which("chafa")
    if not chafa:
        print("[info] chafa yok, kurulum deneniyor...", file=sys.stderr)
        try:
            subprocess.run(["pkg", "install", "-y", "chafa"], check=False, timeout=120)
            chafa = shutil.which("chafa")
        except Exception as e:
            print(f"[warn] chafa kurulum başarısız: {e}", file=sys.stderr)
    if chafa:
        try:
            subprocess.run([chafa, "--size", f"{width}x", path], check=False)
            return True
        except Exception as e:
            print(f"[warn] chafa çalıştırılamadı: {e}", file=sys.stderr)
    return render_ansi(path, width=width)


def main():
    args = sys.argv[1:]
    if not args:
        print("Kullanım: python -m tools.show_image [--embedded|--url URL|<arama>]", file=sys.stderr)
        sys.exit(1)

    embedded = "--embedded" in args
    args = [a for a in args if a != "--embedded"]

    if args and args[0] == "--url":
        if len(args) < 2:
            print("[error] --url için URL gerekli", file=sys.stderr)
            sys.exit(1)
        path = _download(args[1], name_hint="url_download")
        ok = show(path)
        sys.exit(0 if ok else 1)

    query = " ".join(args).strip()
    low = query.lower().replace("ı", "i").replace("ş", "s").replace("ç", "c")
    is_baris = "baris" in low and ("manco" in low or "manço" in low)

    if embedded or is_baris:
        print("[info] gömülü Barış Manço resmi kullanılıyor...", file=sys.stderr)
        path = fetch_embedded_baris_manco()
        if path:
            ok = show(path)
            sys.exit(0 if ok else 1)
        print("[warn] gömülü resim alınamadı, aramaya geçiliyor", file=sys.stderr)

    # Wikipedia dene
    src = wikipedia_image(query)
    if src:
        print(f"[info] wikipedia: {src}", file=sys.stderr)
        try:
            path = _download(src, name_hint=query)
            ok = show(path)
            sys.exit(0 if ok else 1)
        except Exception as e:
            print(f"[warn] indirme: {e}", file=sys.stderr)

    # Google dene
    src = google_images(query)
    if src:
        print(f"[info] google: {src}", file=sys.stderr)
        try:
            path = _download(src, name_hint=query)
            ok = show(path)
            sys.exit(0 if ok else 1)
        except Exception as e:
            print(f"[warn] indirme: {e}", file=sys.stderr)

    print(f"[error] '{query}' için görsel bulunamadı", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
