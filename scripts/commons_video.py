#!/usr/bin/env python3
"""Wikimedia Commons'tan LİSANSLI (CC0/CC BY/CC BY-SA/kamu malı) bir fotoğraf bulup
ffmpeg ile atıflı kısa video yapar. GitHub Actions için (video-manco.yml).

Kullanım: python scripts/commons_video.py --query "Barış Manço" --out reports/video --seconds 10
Lisansı belirsiz / NC / ND / telifli görsel ASLA seçilmez; uygun görsel yoksa hata ile çıkar."""
import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = "losmanchos-video/1.0 (https://github.com/los03/losmanchos; actions bot)"
# izin: CC0, CC BY, CC BY-SA, kamu malı. NC/ND ve diğerleri reddedilir.
IZIN = re.compile(r"^(cc0|cc[- ]by(-sa)?[- ]\d|public domain|pd\b|no restrictions)", re.I)
RED = re.compile(r"(\bnc\b|-nc|\bnd\b|-nd|fair use|all rights|non-?free|unknown|copyrighted)", re.I)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").replace("ı", "i").replace("İ", "I")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _meta(info: dict, key: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", ((info.get("extmetadata") or {}).get(key) or {}).get("value", ""))).strip()


def lisans_uygun(info: dict) -> bool:
    ad = _meta(info, "LicenseShortName")
    return bool(ad) and bool(IZIN.match(ad)) and not RED.search(ad)


def adaylar(sayfalar: dict, ad: str, min_genislik: int = 800) -> list:
    """Commons yanıtından lisansı uygun, adı geçen, yeterince büyük JPEG/PNG adaylar (sıralı)."""
    anahtar = _fold(ad)
    out = []
    for p in sorted((sayfalar or {}).values(), key=lambda x: x.get("index", 0)):
        info = (p.get("imageinfo") or [{}])[0]
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if (info.get("width") or 0) < min_genislik:
            continue
        metin = _fold(p.get("title", "") + " " + _meta(info, "ImageDescription") + " " + _meta(info, "Categories"))
        if anahtar not in metin:
            continue
        if not lisans_uygun(info):
            continue
        out.append({"title": p["title"], "url": info.get("thumburl") or info["url"], "page": info.get("descriptionurl", ""),
                    "artist": _meta(info, "Artist") or "bilinmiyor", "license": _meta(info, "LicenseShortName"),
                    "license_url": _meta(info, "LicenseUrl")})
    return out


def ara(ad: str) -> dict:
    q = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6", "gsrlimit": "30",
         "gsrsearch": f"{ad} filetype:bitmap", "prop": "imageinfo",
         "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "1280"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return (json.load(r).get("query") or {}).get("pages") or {}


def indir(url: str, hedef: Path) -> Path:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        hedef.write_bytes(r.read())
    return hedef


def atif_yaz(a: dict, yol: Path) -> None:
    yol.write_text(
        f"# Görsel atfı\n\n- Dosya: {a['title']}\n- Yazar: {a['artist']}\n- Lisans: {a['license']}"
        f"{(' (' + a['license_url'] + ')') if a['license_url'] else ''}\n- Kaynak: {a['page']}\n\n"
        "Görsel Wikimedia Commons'tan lisansına uygun biçimde kullanılmıştır; lisans şartları (atıf"
        f"{', benzer paylaşım' if 'sa' in a['license'].lower() else ''}) videoya da uygulanır.\n", encoding="utf-8")


def video_yap(gorsel: Path, cikti: Path, baslik: str, atif: str, saniye: int, calisma: Path) -> None:
    t1, t2 = calisma / "baslik.txt", calisma / "atif.txt"
    t1.write_text(baslik, encoding="utf-8")
    t2.write_text(atif, encoding="utf-8")
    fps, kare = 25, 25 * saniye
    zoom = "zoompan=z='min(zoom+0.0007,1.2)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=%d:s=1280x720:fps=%d" % (kare, fps)
    dt = lambda f, boy, y: f"drawtext=fontfile={FONT}:textfile={f}:fontcolor=white:fontsize={boy}:x=(w-text_w)/2:y={y}:box=1:boxcolor=black@0.55:boxborderw=12"
    fc = ("[0:v]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,boxblur=25:5[bg];"
          "[0:v]scale=-2:720:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
          f"{zoom},{dt(t1, 44, 'h*0.08')},{dt(t2, 22, 'h-th-30')},fade=t=in:d=1,fade=t=out:st={saniye - 1}:d=1,format=yuv420p[v]")
    cikti.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(gorsel), "-filter_complex", fc, "-map", "[v]",
                    "-frames:v", str(kare), "-c:v", "libx264", "-crf", "28", "-preset", "veryfast",
                    "-movflags", "+faststart", str(cikti)], check=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", default="Barış Manço")
    ap.add_argument("--out", default="reports/video")
    ap.add_argument("--seconds", type=int, default=10)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cands = adaylar(ara(a.query), a.query)
    if not cands:
        print("HATA: lisansı uygun (CC0/CC BY/CC BY-SA/kamu malı) görsel bulunamadı; lisanssız görsel KULLANILMAZ.", file=sys.stderr)
        return 2
    c = cands[0]
    print(f"seçilen: {c['title']} | {c['license']} | {c['artist']}")
    img = indir(c["url"], out / "kaynak.jpg")
    atif_yaz(c, out / "ATIF.md")
    atif = f"Foto: {c['artist'][:60]} / Wikimedia Commons / {c['license']}"
    with tempfile.TemporaryDirectory() as tmp:
        video_yap(img, out / "baris-manco.mp4", a.query, atif, a.seconds, Path(tmp))
    img.unlink(missing_ok=True)   # ham görsel repoya girmez; yalnız video + ATIF.md
    mb = (out / "baris-manco.mp4").stat().st_size / 1e6
    print(f"video: {out / 'baris-manco.mp4'} ({mb:.1f} MB)")
    return 0 if mb < 10 else 3


if __name__ == "__main__":
    sys.exit(main())
