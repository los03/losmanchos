"""Ağır APK statik analizini Kaggle'a devret (androguard; telefonda ADB/root gerekmez).

  python -m agent.kaggle_apk app.apk            # Kaggle'da çalıştır
  python -m agent.kaggle_apk app.apk --local    # aynı betiği yerelde çalıştır (androguard gerekir)
Çıktı: paket, sürüm, SDK, izinler, bileşenler (exported), debuggable/allowBackup, URL'ler,
sır desenleri (maskeli), native kütüphaneler, imza şemaları. Yalnız YETKİLİ olduğun APK'larda kullan.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

START, END = "=====REPORT=====", "=====END====="

SCRIPT = r'''
import glob, json, os, re, subprocess, sys

p = os.environ.get("APK_PATH") or (glob.glob("/kaggle/input/**/*.apk", recursive=True) or [None])[0]
if not p:
    print("APK bulunamadi"); sys.exit(1)
try:
    import androguard  # noqa
except ImportError:
    pipi = [sys.executable, "-m", "pip", "install"]
    inp = sorted(glob.glob("/kaggle/input/**/*", recursive=True))
    print("[diag] /kaggle/input:", [os.path.relpath(x, "/kaggle/input") for x in inp][:60])
    wdirs = sorted({os.path.dirname(w) for w in glob.glob("/kaggle/input/**/*.whl", recursive=True)} | {os.path.dirname(p)})
    links = [a for d in wdirs for a in ("--find-links", d)]
    r1 = subprocess.run(pipi + ["--no-index"] + links + ["androguard"], capture_output=True, text=True)  # kernel internetsiz olabilir
    print("[diag] pip --no-index rc=%s\n%s" % (r1.returncode, (r1.stdout + r1.stderr)[-1500:]))
    try:
        import androguard  # noqa
    except ImportError:
        r2 = subprocess.run(pipi + ["-q", "androguard"], capture_output=True, text=True)
        print("[diag] pip online rc=%s\n%s" % (r2.returncode, (r2.stdout + r2.stderr)[-800:]))
from androguard.core.apk import APK
a = APK(p)

def g(f, *args):
    try:
        return getattr(a, f)(*args)
    except Exception:
        return None

NS = "{http://schemas.android.com/apk/res/android}"
rep = {"dosya": os.path.basename(p), "boyut": os.path.getsize(p), "paket": g("get_package"),
       "surum": g("get_androidversion_name"), "min_sdk": g("get_min_sdk_version"),
       "target_sdk": g("get_target_sdk_version"), "izinler": sorted(g("get_permissions") or []),
       "imza": {"v1": g("is_signed_v1"), "v2": g("is_signed_v2"), "v3": g("is_signed_v3")}}
try:
    xml = a.get_android_manifest_axml().get_xml_obj()
    app = xml.find("application")
    rep["debuggable"] = app.get(NS + "debuggable") if app is not None else None
    rep["allowBackup"] = app.get(NS + "allowBackup") if app is not None else None
    rep["usesCleartextTraffic"] = app.get(NS + "usesCleartextTraffic") if app is not None else None
    comps = []
    for tag in ("activity", "service", "receiver", "provider"):
        for el in (app.findall(tag) if app is not None else []):
            exp = el.get(NS + "exported")
            has_filter = el.find("intent-filter") is not None
            if exp == "true" or (exp is None and has_filter):
                comps.append({"tur": tag, "ad": el.get(NS + "name"), "exported": exp, "intent_filter": has_filter,
                              "izin": el.get(NS + "permission")})
    rep["exported_bilesenler"] = comps
except Exception as e:
    rep["manifest_hata"] = str(e)[:200]

dex = b""
for n in (g("get_dex_names") or []):
    try:
        dex += a.get_file(n)
    except Exception:
        pass
for n in (a.get_files() if g("get_files") is not None else []):
    if n.endswith((".xml", ".json", ".properties")) and not n.startswith("res/layout"):
        try:
            dex += a.get_file(n)
        except Exception:
            pass
urls = sorted(set(m.decode("latin1") for m in re.findall(rb"https?://[\x21-\x7e]{4,200}", dex)))
rep["url_sayisi"] = len(urls)
rep["urller"] = urls[:80]
pats = {"aws_key": rb"AKIA[0-9A-Z]{16}", "google_api": rb"AIza[0-9A-Za-z_\-]{35}", "github_pat": rb"ghp_[A-Za-z0-9]{36}",
        "slack": rb"xox[bap]-[0-9A-Za-z\-]{10,}", "private_key": rb"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"}
sir = []
for k, rx in pats.items():
    for m in set(re.findall(rx, dex)):
        v = m.decode("latin1"); sir.append({"tur": k, "deger": v[:6] + "..."})
rep["sir_desenleri"] = sir
rep["native_lib"] = sorted(f for f in (g("get_files") or []) if f.endswith(".so"))
print("=====REPORT====="); print(json.dumps(rep, ensure_ascii=False)); print("=====END=====")
'''


def parse_report(stdout: str) -> dict:
    if START not in stdout or END not in stdout:
        raise RuntimeError("rapor bulunamadı: " + stdout[-300:])
    return json.loads(stdout.split(START, 1)[1].split(END, 1)[0].strip())


def analyze_local(path, timeout: int = 600) -> dict:
    r = subprocess.run([sys.executable, "-c", SCRIPT], env=dict(os.environ, APK_PATH=str(path)),
                       capture_output=True, text=True, timeout=timeout)
    return parse_report(r.stdout + r.stderr[-300:] if START not in r.stdout else r.stdout)


def build_wheelhouse(dest) -> list:
    """androguard + bağımlılıkları Kaggle'ın Python 3.13/linux-x86_64 ortamı için indirir (kernel internetsiz olabilir)."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    if not list(dest.glob("androguard*.whl")):
        r = subprocess.run([sys.executable, "-m", "pip", "download", "-q", "androguard", "-d", str(dest),
                            "--python-version", "3.13", "--platform", "manylinux2014_x86_64",
                            "--platform", "manylinux_2_28_x86_64", "--platform", "any", "--only-binary=:all:"],
                           capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            raise RuntimeError("wheel indirilemedi: " + (r.stderr or r.stdout)[-300:])
    return sorted(dest.glob("*.whl"))


def analyze_apk(path, timeout: int = 1200, slug: str = "losmanchos-apk", wheels: bool = True) -> dict:
    """APK'yı (+ çevrimdışı androguard wheel'leri) Kaggle'a yükler, analiz ettirir, rapor sözlüğünü döndürür."""
    from agent.kaggle_job import run_script
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(str(path))
    extra = build_wheelhouse(Path("state") / "wheels") if wheels else []
    with tempfile.TemporaryDirectory() as td:
        shutil.copy(path, Path(td) / "app.apk")  # ad sadeleştirme (unicode/boşluk sorunu yok)
        r = run_script(SCRIPT, slug=slug, internet=True, timeout=timeout, files=[Path(td) / "app.apk", *extra])
    return parse_report(r["stdout"])


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if not a:
        print(__doc__)
        return 1
    try:
        rep = analyze_local(a[0]) if "--local" in a else analyze_apk(a[0])
    except Exception as e:
        print(f"HATA: {e}")
        return 2
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
