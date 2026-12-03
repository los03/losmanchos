"""tools/video_kontrol: uretilen Shorts mp4'ini ffprobe/ffmpeg ile otomatik denetler (bagimlilik yok).
Kullanim: python -m tools.video_kontrol video.mp4 [--json] [--katı] [--gha]
Cikis kodu: 0 = temiz/uyari, 1 = HATA var (--katı: uyari da hata sayilir).
Kontroller: cozunurluk 1080x1920, sure (Shorts 15-175 sn), ses var mi, ses seviyesi (ort/tepe), sessizlik,
donuk (hareketsiz) bolumler, siyah kareler, dosya boyutu."""
import json
import re
import subprocess
import sys

LIM = {"min_s": 15.0, "max_s": 175.0, "mean_db": -40.0, "peak_db": -9.0, "max_mb": 200.0,
       "freeze_s": 4.0, "black_s": 1.0, "silence_s": 12.0}


def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.stdout, p.stderr


def probe(path):
    out, _ = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height,r_frame_rate",
                   "-of", "json", path])
    d = json.loads(out or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    fr = v.get("r_frame_rate", "0/1").split("/")
    fps = float(fr[0]) / float(fr[1] or 1) if len(fr) == 2 else 0.0
    return {"w": v.get("width"), "h": v.get("height"), "fps": round(fps, 2), "audio": a is not None,
            "dur": float(d.get("format", {}).get("duration", 0) or 0), "mb": float(d.get("format", {}).get("size", 0) or 0) / 1e6}


def volume(path):
    _, err = _run(["ffmpeg", "-hide_banner", "-i", path, "-af", "volumedetect", "-vn", "-f", "null", "-"])
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", err)
    k = re.search(r"max_volume:\s*(-?[\d.]+) dB", err)
    return (float(m.group(1)) if m else None, float(k.group(1)) if k else None)


def segments(path, vf, tag, pat_start, pat_dur):
    _, err = _run(["ffmpeg", "-hide_banner", "-i", path, "-an", "-vf", vf, "-f", "null", "-"])
    return [float(x) for x in re.findall(pat_dur, err)]


def silences(path, lim):
    _, err = _run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", f"silencedetect=n=-45dB:d={lim}", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"silence_duration:\s*([\d.]+)", err)]


def check(path, lim=None):
    L = dict(LIM, **(lim or {}))
    pr = probe(path)
    err, warn = [], []
    if (pr["w"], pr["h"]) != (1080, 1920):
        err.append(f"cozunurluk {pr['w']}x{pr['h']} (beklenen 1080x1920)")
    if pr["dur"] < L["min_s"]:
        warn.append(f"cok kisa: {pr['dur']:.0f} sn (< {L['min_s']:.0f}); kod/okuma icin sure ver (150 sn onerilir)")
    if pr["dur"] > L["max_s"]:
        err.append(f"Shorts siniri asildi: {pr['dur']:.0f} sn")
    if pr["fps"] and abs(pr["fps"] - 30) > 1:
        warn.append(f"fps {pr['fps']} (beklenen 30)")
    if pr["mb"] > L["max_mb"]:
        warn.append(f"dosya buyuk: {pr['mb']:.0f} MB")
    mean = peak = None
    if not pr["audio"]:
        err.append("ses akisi yok")
    else:
        mean, peak = volume(path)
        if peak is None:
            err.append("ses olculemedi")
        else:
            if peak < L["peak_db"]:
                err.append(f"ses cok kisik: tepe {peak:.1f} dB (>= {L['peak_db']:.0f} olmali)")
            if mean is not None and mean < L["mean_db"]:
                warn.append(f"ortalama ses dusuk: {mean:.1f} dB")
        sil = silences(path, L["silence_s"])
        if sil:
            warn.append(f"{len(sil)} uzun sessizlik (en uzun {max(sil):.0f} sn)")
    fz = segments(path, f"freezedetect=n=-55dB:d={L['freeze_s']}", "freeze", "", r"freeze_duration:\s*([\d.]+)")
    if fz:
        warn.append(f"{len(fz)} donuk bolum (en uzun {max(fz):.0f} sn): ekran hareketsiz kaliyor")
    bk = segments(path, f"blackdetect=d={L['black_s']}:pix_th=0.06", "black", "", r"black_duration:([\d.]+)")
    if bk:
        err.append(f"{len(bk)} siyah ekran bolumu (en uzun {max(bk):.1f} sn)")
    return {"ok": not err, "errors": err, "warnings": warn, "probe": pr, "mean_db": mean, "peak_db": peak}


def main(a):
    if not a or a[0].startswith("-"):
        sys.exit(__doc__)
    r = check(a[0])
    if "--json" in a:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        pr = r["probe"]
        print(f"{a[0]}: {pr['w']}x{pr['h']} {pr['fps']}fps {pr['dur']:.1f}s {pr['mb']:.1f}MB ses ort/tepe {r['mean_db']}/{r['peak_db']} dB")
        for e in r["errors"]:
            print("HATA:", e)
        for w in r["warnings"]:
            print("UYARI:", w)
        print("SONUC:", "TEMIZ" if not r["errors"] and not r["warnings"] else ("UYARILI" if r["ok"] else "HATALI"))
        if "--gha" in a:   # GitHub Actions annotation (log indirilemese bile API'den okunur)
            for e in r["errors"]:
                print(f"::error::video_kontrol {a[0]}: {e}")
            for w in r["warnings"]:
                print(f"::warning::video_kontrol {a[0]}: {w}")
    strict = "--katı" in a or "--kati" in a
    sys.exit(1 if (r["errors"] or (strict and r["warnings"])) else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
