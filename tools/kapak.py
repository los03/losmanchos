"""tools/kapak: senaryonun kancasindan (hook) kapak/thumbnail PNG uretir (Pillow).
Kullanim:
  python -m tools.kapak <senaryo_adi> [out.png]        # 1080x1920 (Shorts)
  python -m tools.kapak --hook "metin" out.png [--yatay]  # 1280x720 (YouTube)
  python -m tools.kapak --hepsi reports/kapak            # tum senaryolar
  python -m tools.kapak --gom video.mp4 kapak.png        # kapagi mp4'un ICINE gom (ffmpeg, yeniden kodlama yok)
Gereken: pip install pillow (CI'da kurulur; Termux'ta istege bagli)."""
import json
import math
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
         "/system/fonts/Roboto-Bold.ttf", "DejaVuSans-Bold.ttf"]
ACCENT = ["#30d158", "#0a84ff", "#ff9f0a", "#bf5af2", "#ff453a"]


def _font(size):
    from PIL import ImageFont
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def senaryo(ad):
    for s in json.loads((HERE / "senaryolar.json").read_text(encoding="utf-8")):
        if s.get("ad") == ad:
            return s
    raise KeyError(ad)


def wrap(draw, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(draw, text, maxw, maxh, start=130, lo=48):
    """Metni kutuya sigdiran en buyuk punto (okunur kalir, tasmaz)."""
    for size in range(start, lo - 1, -4):
        f = _font(size)
        lines = wrap(draw, text, f, maxw)
        if len(lines) * size * 1.18 <= maxh and all(draw.textlength(l, font=f) <= maxw for l in lines):
            return f, lines, size
    f = _font(lo)
    return f, wrap(draw, text, f, maxw), lo


def render(hook, out, size=(1080, 1920), seed=7):
    from PIL import Image, ImageDraw
    W, H = size
    rnd = random.Random(seed)
    img = Image.new("RGB", size, "#05080f")
    d = ImageDraw.Draw(img)
    for y in range(H):                                   # dikey gradyan
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(5 + 10 * k), int(8 + 22 * k), int(15 + 40 * k)))
    pts = [(rnd.randint(0, W), rnd.randint(int(H * .55), H)) for _ in range(46)]   # alt yarida ag
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            if math.dist(a, b) < W * .22:
                d.line([a, b], fill="#12384d", width=2)
    for x, y in pts:
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=rnd.choice(ACCENT))
    pad = int(W * .08)
    f, lines, fs = fit(d, hook.strip(), W - 2 * pad, H * .46, start=int(W * .12))
    lh = int(fs * 1.18)
    y0 = int(H * .10)
    for i, l in enumerate(lines):
        col = "#ffd60a" if i == len(lines) - 1 else "#ffffff"
        d.text((pad + 3, y0 + i * lh + 4), l, font=f, fill="#000000")      # golge
        d.text((pad, y0 + i * lh), l, font=f, fill=col)
    d.rounded_rectangle([pad, y0 + len(lines) * lh + 24, pad + int(W * .18), y0 + len(lines) * lh + 34], 5, fill="#30d158")
    wf = _font(int(W * .04))
    d.text((pad, H - int(H * .06)), "@mindenginecore", font=wf, fill="#8aa0b8")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return {"lines": lines, "font": fs, "size": size}


def gom(mp4, png):
    """Kapak PNG'sini mp4'un icine 'attached_pic' olarak gomer (video/ses kopyalanir, yeniden kodlama yok).
    Basarisizsa dosyaya dokunmaz ve False doner."""
    tmp = str(mp4) + ".kapak.tmp.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-i", str(png),
           "-map", "0", "-map", "1", "-c", "copy", "-disposition:v:1", "attached_pic", tmp]
    try:
        subprocess.run(cmd, check=True, timeout=300)
        if os.path.getsize(tmp) < os.path.getsize(mp4) * 0.9:
            raise RuntimeError("cikti beklenenden kucuk")
        shutil.move(tmp, mp4)
        return True
    except (OSError, subprocess.SubprocessError, RuntimeError) as e:
        print(f"kapak gomulemedi: {e}", file=sys.stderr)
        if os.path.exists(tmp):
            os.remove(tmp)
        return False


def main(a):
    if not a:
        sys.exit(__doc__)
    yatay = "--yatay" in a
    a = [x for x in a if x != "--yatay"]
    size = (1280, 720) if yatay else (1080, 1920)
    if a[0] == "--gom":
        sys.exit(0 if gom(a[1], a[2]) else 1)
    if a[0] == "--hook":
        print(render(a[1], a[2], size))
    elif a[0] == "--hepsi":
        d = Path(a[1] if len(a) > 1 else "reports/kapak")
        for s in json.loads((HERE / "senaryolar.json").read_text(encoding="utf-8")):
            render(s.get("hook") or s["ad"], d / f"kapak-{s['ad']}.png", size)
        print("tamam:", d)
    else:
        s = senaryo(a[0])
        out = a[1] if len(a) > 1 else f"reports/kapak-{a[0]}.png"
        print(render(s.get("hook") or s["ad"], out, size))


if __name__ == "__main__":
    main(sys.argv[1:])
