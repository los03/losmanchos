#!/usr/bin/env python3
"""losmanchos - Terminal görsel arama/gösterme.

Kullanım:
    python tools/show_image.py "Barış Manço"
    python tools/show_image.py                # varsayılan: Barış Manço
    python tools/show_image.py --wiki "..."   # sadece Wikipedia (Google'ı atla)
    python tools/show_image.py --no-install   # otomatik chafa kurulumunu atla

Arama sırası:
    1) Google Görseller (HTML scraping) — birincil
    2) Wikipedia (tr) API — yedek (telifsiz, güvenilir)

Render sırası:
    1) chafa / timg / jp2a / img2txt (kuruluysa)
    2) ImageMagick 'convert' + ANSI blok fallback
    3) chafa otomatik kurulum denemesi (pkg install chafa)

Gereksinimler:
    pkg install python chafa   (chafa önerilen)
"""

import sys
import re
import subprocess
import shutil
import urllib.request
import urllib.parse
import json
from pathlib import Path


VIEWERS = ["chafa", "timg", "jp2a", "img2txt"]
UA = "losmanchos/1.0 (terminal image viewer; +https://github.com)"
GOOGLE_UA = (
    "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)
DEFAULT_QUERY = "Barış Manço"


def pick_viewer():
    """Sistemde kurulu ilk görsel render aracını döndür."""
    for v in VIEWERS:
        if shutil.which(v):
            return v
    return None


def try_install_chafa():
    """chafa yoksa Termux pkg ile kurmayı dene. Başarılıysa True döndür."""
    if shutil.which("chafa"):
        return True
    if not shutil.which("pkg"):
        print("[!] 'pkg' bulunamadı (Termux değil?). Otomatik kurulum atlandı.")
        print("    Kurulum: sudo apt install chafa   veya   brew install chafa")
        return False
    print("[*] chafa kurulu değil, otomatik kurulum deneniyor: pkg install -y chafa")
    try:
        r = subprocess.run(
            ["pkg", "install", "-y", "chafa"],
            capture_output=True, text=True, timeout=180,
        )
        if r.returncode == 0 and shutil.which("chafa"):
            print("[+] chafa kuruldu.")
            return True
        print(f"[!] Otomatik kurulum başarısız (kod={r.returncode}).")
        if r.stderr:
            print("    " + r.stderr.strip().splitlines()[-1])
    except Exception as e:
        print(f"[!] Otomatik kurulum hatası: {e}")
    return False


def ansi_fallback_render(path: Path, width: int = 40):
    """ImageMagick 'convert' varsa ANSI bloklarla kaba bir render yap."""
    conv = shutil.which("convert") or shutil.which("magick")
    if not conv:
        print("[!] Fallback için ImageMagick (convert) da yok.")
        print("    Kurulum: pkg install imagemagick")
        return False
    try:
        r = subprocess.run(
            [conv, str(path), "-resize", f"{width}x", "-depth", "8", "txt:-"],
            capture_output=True, text=True, timeout=60,
        )
        if r.returncode != 0:
            return False
        # ImageMagick 'txt:' formatı: "x,y: (r,g,b)  #RRGGBB  name"
        pixels = {}
        for line in r.stdout.splitlines():
            m = re.match(r"(\d+),(\d+):\s+\(\s*(\d+),\s*(\d+),\s*(\d+)", line)
            if m:
                x, y, rr, gg, bb = map(int, m.groups())
                pixels[(x, y)] = (rr, gg, bb)
        if not pixels:
            return False
        max_x = max(p[0] for p in pixels) + 1
        max_y = max(p[1] for p in pixels) + 1
        # Yarım blok karakteri ile 2 satırı tek satıra indir
        out_lines = []
        for y in range(0, max_y, 2):
            row = []
            for x in range(max_x):
                top = pixels.get((x, y))
                bot = pixels.get((x, y + 1)) if y + 1 < max_y else None
                if top and bot:
                    row.append(
                        f"\x1b[38;2;{top[0]};{top[1]};{top[2]}m"
                        f"\x1b[48;2;{bot[0]};{bot[1]};{bot[2]}m▀"
                    )
                elif top:
                    row.append(f"\x1b[38;2;{top[0]};{top[1]};{top[2]}m▀")
                else:
                    row.append(" ")
            row.append("\x1b[0m")
            out_lines.append("".join(row))
        print("\n".join(out_lines))
        return True
    except Exception as e:
        print(f"[!] Fallback render hatası: {e}")
        return False


def google_image(query, lang="tr"):
    """Google Görseller HTML'inden ilk makul görsel URL'sini çıkar (scraping)."""
    qs = urllib.parse.urlencode({"q": query, "tbm": "isch", "hl": lang})
    url = f"https://www.google.com/search?{qs}"
    req = urllib.request.Request(url, headers={"User-Agent": GOOGLE_UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", "replace")
    # Google img etiketlerinde src veya data-src olabilir
    candidates = re.findall(r'<img[^>]+src="(https?://[^"]+)"', html)
    candidates += re.findall(r'<img[^>]+data-src="(https?://[^"]+)"', html)
    for c in candidates:
        cl = c.lower()
        if any(x in cl for x in ("gstatic.com/images?q=tbn", "/favicon", ".svg")):
            continue
        if any(cl.split("?", 1)[0].endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif")):
            return c, query
    return None, query


def wikipedia_image(query, lang="tr"):
    """Wikipedia API'sinden sayfa ana görselini al."""
    api = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        "action": "query", "format": "json", "prop": "pageimages",
        "piprop": "original|name", "titles": query, "redirects": 1,
    }
    url = api + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    pages = data.get("query", {}).get("pages", {})
    for _, page in pages.items():
        if "original" in page and page["original"].get("source"):
            return page["original"]["source"], page.get("title", query)
    return None, query


def download(url, dest: Path):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


def display(viewer, path: Path):
    """Seçilen görselleyici ile resmi göster."""
    if not viewer:
        return False
    if viewer == "chafa":
        cmd = ["chafa", "--size", "60x40", str(path)]
    elif viewer == "timg":
        cmd = ["timg", "-g", "60x40", str(path)]
    elif viewer == "jp2a":
        cmd = ["jp2a", "--width=60", str(path)]
    else:
        cmd = [viewer, str(path)]
    try:
        subprocess.run(cmd, check=False)
        return True
    except Exception as e:
        print(f"[!] Render hatası ({viewer}): {e}")
        return False


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    no_install = "--no-install" in flags
    wiki_only = "--wiki" in flags

    query = args[0] if args else DEFAULT_QUERY

    # 1) Görsel URL'sini bul
    url = None
    title = query
    if not wiki_only:
        print(f"[*] Google Görseller aranıyor: {query}")
        try:
            url, title = google_image(query)
            if url:
                print("[+] Kaynak: Google Görseller")
            else:
                print("[!] Google'da sonuç çıkmadı, Wikipedia'ya geçiliyor.")
        except Exception as e:
            print(f"[!] Google hatası: {e} -> Wikipedia'ya geçiliyor.")

    if not url:
        print(f"[*] Wikipedia (tr) aranıyor: {query}")
        try:
            url, title = wikipedia_image(query)
            if url:
                print("[+] Kaynak: Wikipedia")
        except Exception as e:
            print(f"[!] Wikipedia hatası: {e}")

    if not url:
        print(f"[!] '{query}' için görsel bulunamadı.")
        return 1

    print(f"[+] Sayfa : {title}")
    print(f"[+] Görsel: {url}")

    cache = Path.home() / ".cache" / "losmanchos_img"
    cache.mkdir(parents=True, exist_ok=True)

    ext = "jpg"
    base = url.split("?", 1)[0]
    if "." in base.rsplit("/", 1)[-1]:
        cand = base.rsplit(".", 1)[-1].lower()
        if cand in {"jpg", "jpeg", "png", "gif", "webp", "svg"}:
            ext = "jpg" if cand == "jpeg" else cand
    dest = cache / f"img.{ext}"

    print(f"[*] İndiriliyor -> {dest}")
    try:
        download(url, dest)
    except Exception as e:
        print(f"[!] İndirme hatası: {e}")
        return 1

    # 2) Görselleyici seç; yoksa kurmayı dene; olmazsa ANSI fallback
    viewer = pick_viewer()
    if not viewer and not no_install:
        if try_install_chafa():
            viewer = "chafa"

    print()
    if viewer:
        print(f"[+] Render ({viewer}):\n")
        if display(viewer, dest):
            print()
            return 0
        print("[!] Görselleyici başarısız, ANSI fallback deneniyor...")

    print("[*] ANSI fallback render (ImageMagick)...\n")
    if ansi_fallback_render(dest):
        print()
        return 0

    print("[!] Hiçbir render yöntemi çalışmadı.")
    print("    Kurulum: pkg install chafa   veya   pkg install imagemagick")
    print(f"    İndirilen dosya: {dest}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
