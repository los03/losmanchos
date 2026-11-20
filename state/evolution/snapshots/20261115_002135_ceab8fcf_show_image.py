#!/usr/bin/env python3
"""losmanchos - Terminal görsel arama/gösterme.

Kullanım:
    python tools/show_image.py "Barış Manço"
    python tools/show_image.py                # varsayılan: Barış Manço

Not: Google'ın kendi görsel arama sayfası API'siz kazımaya kapalıdır.
Bu araç Wikipedia (tr) API'sini kullanır — telifsiz, hızlı, güvenilir.

Gereksinimler:
    pkg install python chafa   (chafa önerilen)
    # alternatifler: timg, jp2a, img2txt (libcaca)
"""

import sys
import subprocess
import shutil
import urllib.request
import urllib.parse
import json
from pathlib import Path


VIEWERS = ["chafa", "timg", "jp2a", "img2txt"]
UA = "losmanchos/1.0 (terminal image viewer; +https://github.com)"


def pick_viewer():
    """Sistemde kurulu ilk görsel render aracını döndür."""
    for v in VIEWERS:
        if shutil.which(v):
            return v
    return None


def wikipedia_image(query, lang="tr"):
    """Wikipedia pageimages API'sinden sayfa görselini bul."""
    api = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "titles": query,
        "prop": "pageimages",
        "format": "json",
        "pithumbsize": 800,
        "redirects": 1,
    }
    qs = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{api}?{qs}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r)

    pages = data.get("query", {}).get("pages", {})
    for _pid, page in pages.items():
        thumb = page.get("thumbnail", {}).get("source")
        if thumb:
            return thumb, page.get("title", query)
    return None, None


def download(url, dest):
    """Görseli diske indir."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


def display(viewer, path):
    """Seçilen araçla terminalde göster."""
    if viewer == "chafa":
        subprocess.run(["chafa", "--size=60x40", str(path)], check=False)
    elif viewer == "timg":
        subprocess.run(["timg", "-g", "60x40", str(path)], check=False)
    elif viewer == "jp2a":
        subprocess.run(["jp2a", "--width=60", str(path)], check=False)
    elif viewer == "img2txt":
        subprocess.run(["img2txt", "-W", "60", "-H", "40", str(path)], check=False)
    else:
        print(f"[?] Bilinmeyen görüntüleyici: {viewer}")


def main():
    query = " ".join(sys.argv[1:]).strip() or "Barış Manço"

    viewer = pick_viewer()
    if not viewer:
        print("[!] Terminal görsel aracı bulunamadı.")
        print("    Kurmak için: pkg install chafa")
        print("    Alternatifler: pkg install timg / jp2a / libcaca")
        return 1

    print(f"[*] Wikipedia (tr) aranıyor: {query}")
    try:
        url, title = wikipedia_image(query)
    except Exception as e:
        print(f"[!] Arama hatası: {e}")
        return 1

    if not url:
        print(f"[!] '{query}' için görsel bulunamadı.")
        return 1

    print(f"[+] Sayfa : {title}")
    print(f"[+] Görsel: {url}")

    cache = Path.home() / ".cache" / "losmanchos_img"
    cache.mkdir(parents=True, exist_ok=True)

    # Uzantıyı URL'den güvenli çıkar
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

    print(f"[+] Render ({viewer}):\n")
    display(viewer, dest)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
