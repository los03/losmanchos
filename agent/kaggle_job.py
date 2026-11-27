"""Kaggle entegrasyonu: ağır işleri (APK analizi, GPU) Kaggle kernel'ine devret.

Kimlik: KAGGLE_USERNAME + KAGGLE_KEY (env) veya ~/.kaggle/kaggle.json.
Anahtarı ASLA commit'leme/loglama (çıktıdan maskelenir). Gerekli: `pip install kaggle six` (opsiyonel bağımlılık).

Kullanım:
  python -m agent.kaggle_job ping
  python -m agent.kaggle_job run betik.py [--gpu] [--no-internet] [--slug ad] [--timeout 1800] [--file veri ...]
  (--file: dosyalar özel dataset olarak yüklenir, kernel'de /kaggle/input/<slug>-data/ altında durur)
  python -m agent.kaggle_job status kullanici/slug
Kod içinden: from agent.kaggle_job import run_script
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


class KaggleError(RuntimeError):
    pass


def _env() -> dict:
    env = dict(os.environ)
    if not (env.get("KAGGLE_USERNAME") and env.get("KAGGLE_KEY")):
        p = Path.home() / ".kaggle" / "kaggle.json"
        if p.exists():
            try:
                d = json.loads(p.read_text())
                env["KAGGLE_USERNAME"], env["KAGGLE_KEY"] = d["username"], d["key"]
            except (ValueError, KeyError, OSError):
                pass
    if not (env.get("KAGGLE_USERNAME") and env.get("KAGGLE_KEY")):
        raise KaggleError("Kaggle kimliği yok (KAGGLE_USERNAME/KAGGLE_KEY)")
    return env


def _cli(args: list, env: dict, timeout: int = 180) -> str:
    try:
        r = subprocess.run(["kaggle", *args], env=env, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise KaggleError("kaggle CLI yok: pip install kaggle six")
    except subprocess.TimeoutExpired:
        raise KaggleError(f"kaggle {' '.join(args[:2])} zaman aşımı")
    out = (r.stdout or "") + (r.stderr or "")
    for secret in (env.get("KAGGLE_KEY"),):
        if secret:
            out = out.replace(secret, "***")
    if r.returncode != 0:
        raise KaggleError(f"kaggle {' '.join(args[:2])} başarısız: {out[-300:].strip()}")
    return out


def _status(out: str) -> str:
    m = re.search(r'status\s+"?([A-Za-z_.]+)"?', out)
    return m.group(1).split(".")[-1].upper() if m else "UNKNOWN"


def _upload_dataset(env: dict, name: str, files: list, _sleep=time.sleep, wait: int = 1200, poll: int = 15) -> str:
    """Dosyaları özel Kaggle dataset'ine yükler (varsa yeni sürüm), hazır olana dek bekler."""
    ref = f"{env['KAGGLE_USERNAME']}/{name}"
    names = sorted({Path(f).name for f in files})
    with tempfile.TemporaryDirectory() as td:
        for f in files:
            shutil.copy(f, Path(td) / Path(f).name)
        (Path(td) / "dataset-metadata.json").write_text(json.dumps(
            {"title": name, "id": ref, "licenses": [{"name": "CC0-1.0"}]}), encoding="utf-8")
        try:
            create_out = _cli(["datasets", "create", "-p", td], env, timeout=900)
            print(f"[kaggle] datasets create -> {create_out.strip()[:500]}", file=sys.stderr)
        except KaggleError as e:
            if "exist" in str(e).lower() or "409" in str(e):
                create_out = _cli(["datasets", "version", "-p", td, "-m", "guncelleme"], env, timeout=900)
                print(f"[kaggle] datasets version -> {create_out.strip()[:500]}", file=sys.stderr)
            else:
                raise
    deadline = time.time() + wait
    while time.time() < deadline:
        try:
            out = _cli(["datasets", "status", ref], env).lower()
        except KaggleError:
            out = ""
        # "ready" yeni sürüm işlenmeden ESKİ sürüm için de döner -> yüklenen her dosya listede görünene dek bekle
        if "ready" in out and _has_files(ref, names, env):
            return ref
        _sleep(poll)
    # TEŞHİS: 20dk sonunda neden gerçekte başarısız olduğunu gör (önceden yalnız names[:5] basılıyordu)
    try:
        last_status = _cli(["datasets", "status", ref], env)
    except KaggleError as e:
        last_status = f"(status hatası: {e})"
    try:
        last_listing = _cli(["datasets", "files", "--page-size", "200", ref], env)
    except KaggleError as e:
        last_listing = f"(files hatası: {e})"
    raise KaggleError(
        f"dataset {ref} hazır olmadı (dosyalar listede yok: {names[:5]})\n"
        f"son status: {last_status.strip()[:300]}\n"
        f"son dosya listesi: {last_listing.strip()[:600]}"
    )


def _has_files(ref: str, names: list, env: dict) -> bool:
    try:
        listing = _cli(["datasets", "files", "--page-size", "200", ref], env)  # varsayılan sayfa ~20 dosya
    except KaggleError:
        return False
    return all(n in listing for n in names)


def ping() -> str:
    """Kimliği doğrular; kullanıcı adını döndürür."""
    env = _env()
    _cli(["kernels", "list", "--mine", "--page-size", "1"], env)
    return env["KAGGLE_USERNAME"]


def status(ref: str) -> str:
    return _status(_cli(["kernels", "status", ref], _env()))


def run_script(code: str, slug: str = "losmanchos-job", gpu: bool = False, internet: bool = True,
               timeout: int = 1800, poll: int = 15, out_dir=None, files=None, _sleep=time.sleep,
               ds_wait: int = 1200) -> dict:
    """Betiği Kaggle'da (özel kernel) çalıştırır, bitince çıktıyı indirir.
    ds_wait: dosyalar varsa, dataset'in yeni sürümü işleyip tüm dosyaları listelemesi için üst sınır (sn);
    büyük wheelhouse'larda (örn. androguard ~28MB/40 dosya) Kaggle'ın işlemesi birkaç dakikayı bulabilir.
    Dönüş: {'ref','status','dir','files'}; kernel hata verirse KaggleError."""
    env = _env()
    slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-") or "losmanchos-job"
    ref = f"{env['KAGGLE_USERNAME']}/{slug}"
    out = Path(out_dir) if out_dir else Path("state") / "kaggle" / slug
    out.mkdir(parents=True, exist_ok=True)
    ds_ref = _upload_dataset(env, f"{slug}-data", list(files), _sleep, wait=ds_wait) if files else None
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "script.py").write_text(code, encoding="utf-8")
        (Path(td) / "kernel-metadata.json").write_text(json.dumps({
            "id": ref, "title": slug, "code_file": "script.py", "language": "python",
            "kernel_type": "script", "is_private": True, "enable_gpu": bool(gpu),
            "enable_internet": bool(internet), "dataset_sources": [ds_ref] if ds_ref else [], "competition_sources": [],
            "kernel_sources": [],
        }), encoding="utf-8")
        _cli(["kernels", "push", "-p", td], env)
    deadline = time.time() + timeout
    st = "QUEUED"
    while time.time() < deadline:
        _sleep(poll)
        st = _status(_cli(["kernels", "status", ref], env))
        if st in ("COMPLETE", "ERROR", "CANCELACKNOWLEDGED", "CANCEL_ACKNOWLEDGED"):
            break
    else:
        raise KaggleError(f"{ref} zaman aşımı (son durum {st})")
    try:
        _cli(["kernels", "output", ref, "-p", str(out)], env, timeout=300)
    except KaggleError:
        if st == "COMPLETE":
            raise
    files = sorted(p.name for p in out.iterdir())
    if st != "COMPLETE":
        tail = read_stdout(out, ("stdout", "stderr"))[-700:].strip()
        raise KaggleError(f"{ref} durum={st}; çıktı: {out}\n{tail}")
    return {"ref": ref, "status": st, "dir": str(out), "files": files, "stdout": read_stdout(out)[-4000:]}


def read_stdout(out_dir, streams=("stdout",)) -> str:
    """Kaggle .log (JSON akışı) dosyasından seçili akışların (varsayılan yalnız stdout) metnini çıkarır."""
    txt = []
    for f in sorted(Path(out_dir).glob("*.log")):
        try:
            for ev in json.loads(f.read_text(encoding="utf-8")):
                if ev.get("stream_name") in streams:
                    txt.append(ev.get("data", ""))
        except (ValueError, OSError, AttributeError):
            continue
    return "".join(txt)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    try:
        if not a or a[0] == "ping":
            print(f"kaggle ok: {ping()}")
        elif a[0] == "status" and len(a) > 1:
            print(status(a[1]))
        elif a[0] == "run" and len(a) > 1:
            opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
            r = run_script(Path(a[1]).read_text(encoding="utf-8"), slug=opt("--slug", "losmanchos-job"),
                           gpu="--gpu" in a, internet="--no-internet" not in a,
                           timeout=int(opt("--timeout", 1800)),
                           files=[a[i + 1] for i, x in enumerate(a) if x == "--file" and i + 1 < len(a)] or None)
            print(json.dumps(r, ensure_ascii=False))
        else:
            print(__doc__)
            return 1
    except KaggleError as e:
        print(f"HATA: {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
