#!/usr/bin/env python3
"""losmanchos - Terminal görsel arama/gösterme.

Kullanım:
    python tools/show_image.py "Barış Manço"
    python tools/show_image.py                # varsayılan: Barış Manço
    python tools/show_image.py --wiki "..."   # sadece Wikipedia (Google'ı atla)

Arama sırası:
    1) Google Görseller (HTML scraping) — birincil
    2) Wikipedia (tr) API — yedek (telifsiz, güvenilir)

Gereksinimler:
    pkg install python chafa   (chafa önerilen)
    # alternatifler: timg, jp2a, img2txt (libcaca)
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


def pick_viewer():
    """Sistemde kurulu ilk görsel render aracını döndür."""
    for v in VIEWERS:
        if shutil.which(v):
            return v
    return None


def google_image(query, lang="tr"):
    """Google Görseller HTML'inden ilk makul görsel URL'sini çıkar (scraping)."""
    qs = urllib.parse.urlencode({"q": query, "tbm": "isch", "hl": lang})
    url = f"https://www.google.com/search?{qs}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": GOOGLE_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", "replace")

    pat = re.compile(
        r'https?://[^\s"\'<>\\]+?\.(?:jpg|jpeg|png|webp)',
        re.IGNORECASE,
    )
    blocked = ("gstatic.com", "google.com", "googleusercontent.com", "schema.org")
    for m in pat.finditer(html):
        u = m.group(0)
        low = u.lower()
        if any(b in low for b in blocked):
            continue
        if re.search(r'/(?:logo|icon|sprite|favicon|spinner|loading|placeholder)[^/]*\.', low):
            continue
        return u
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
        data = json.loads(r.read().decode("utf-8"))
    pages = data.get("query", {}).get("pages", {})
    for _pid, page in pages.items():
        thumb = page.get("thumbnail", {}).get("source")
        title = page.get("title", query)
        if thumb:
            return thumb, title
    return None, None


def download(url, dest):
    """URL'yi diske indir."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    return dest


def display(viewer, path):
    """Seçilen aracı çalıştırarak görseli terminalde render et."""
    if viewer == "chafa":
        cmd = [viewer, "--size", "60x40", "--animate=off", str(path)]
    elif viewer == "timg":
        cmd = [viewer, "-g", "60x40", str(path)]
    elif viewer == "jp2a":
        cmd = [viewer, "--width=60", str(path)]
    elif viewer == "img2txt":
        cmd = [viewer, "-W", "60", str(path)]
    else:
        cmd = [viewer, str(path)]
    try:
        subprocess.run(cmd, check=False)
    except Exception as e:
        print(f"[!] Render hatası: {e}")


def main():
    raw = sys.argv[1:]
    force_wiki = "--wiki" in raw
    words = [a for a in raw if not a.startswith("--")]
    query = " ".join(words).strip() or "Barış Manço"

    viewer = pick_viewer()
    if not viewer:
        print("[!] Terminal görsel aracı bulunamadı.")
        print("    Kurmak için: pkg install chafa")
        print("    Alternatifler: pkg install timg / jp2a / libcaca")
        return 1

    url = None
    title = None

    if not force_wiki:
        print(f"[*] Google Görseller aranıyor: {query}")
        try:
            url = google_image(query)
            if url:
                title = query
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
