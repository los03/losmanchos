"""setup_yfinance.py — yfinance'i Termux'ta saglam sekilde kurar.

Sorunlar:
  - lxml derleme hatasi (libxml2/libxslt eksik)
  - curl_cffi derleme hatasi (clang, rust gerekli)
  - pandas/numpy wheel uyumsuzlugu

Strateji (sirayla denenir):
  1. Sistem bagimliliklarini kur (pkg)
  2. pip'i guncelle
  3. numpy/pandas wheel'lerini once kur
  4. lxml wheel varsa onu kullan, yoksa derleme icin libxml2 kur
  5. curl_cffi'yi atla (yfinance artik zorunlu tutmuyor bazi surumlerde)
  6. yfinance --no-deps ile kur, eksikleri elle tamamla
"""
import os
import subprocess
import sys
import shutil


def run(cmd, check=False, shell=True, timeout=600):
    print(f"\n$ {cmd}")
    try:
        r = subprocess.run(
            cmd, shell=shell, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        print(f"  [timeout] {timeout}s")
        return None
    out = (r.stdout or "") + (r.stderr or "")
    print(out[-2000:] if len(out) > 2000 else out)
    if check and r.returncode != 0:
        raise RuntimeError(f"komut basarisiz: {cmd}")
    return r


def have_cmd(name):
    return shutil.which(name) is not None


def pip_has(pkg):
    r = subprocess.run(
        [sys.executable, "-m", "pip", "show", pkg],
        capture_output=True, text=True,
    )
    return r.returncode == 0


def step_system_deps():
    if not have_cmd("pkg"):
        print("[skip] pkg yok, Termux degil")
        return
    print("=== 1) Sistem bagimliliklari ===")
    run("pkg install -y libxml2 libxslt libiconv openssl 2>&1 | tail -20", timeout=900)


def step_pip_upgrade():
    print("=== 2) pip/setuptools/wheel guncelle ===")
    run(f"{sys.executable} -m pip install --upgrade pip setuptools wheel 2>&1 | tail -10")


def step_numeric():
    print("=== 3) numpy/pandas wheel ===")
    for pkg in ("numpy", "pandas"):
        if pip_has(pkg):
            print(f"[ok] {pkg} zaten kurulu")
            continue
        run(f"{sys.executable} -m pip install --only-binary=:all: {pkg} 2>&1 | tail -15")


def step_lxml():
    print("=== 4) lxml ===")
    if pip_has("lxml"):
        print("[ok] lxml zaten kurulu")
        return
    # once wheel dene
    r = run(f"{sys.executable} -m pip install --only-binary=:all: lxml 2>&1 | tail -10")
    if pip_has("lxml"):
        return
    # derleme dene
    print("[!] lxml wheel yok, kaynaktan derleniyor...")
    env = os.environ.copy()
    env["CFLAGS"] = "-I$PREFIX/include/libxml2"
    run(
        f"{sys.executable} -m pip install lxml 2>&1 | tail -20",
        timeout=1800,
    )


def step_curl_cffi():
    print("=== 5) curl_cffi (opsiyonel) ===")
    if pip_has("curl_cffi"):
        print("[ok] curl_cffi zaten kurulu")
        return
    r = run(f"{sys.executable} -m pip install --only-binary=:all: curl_cffi 2>&1 | tail -10")
    if not pip_has("curl_cffi"):
        print("[!] curl_cffi kurulamadi — yfinance bunsuz da calisabiliyor")


def step_yfinance():
    print("=== 6) yfinance ===")
    if pip_has("yfinance"):
        print("[ok] yfinance zaten kurulu")
        return True
    # once normal
    run(f"{sys.executable} -m pip install yfinance 2>&1 | tail -20", timeout=1200)
    if pip_has("yfinance"):
        return True
    # --no-deps fallback
    print("[!] normal kurulum basarisiz, --no-deps deneniyor")
    run(f"{sys.executable} -m pip install --no-deps yfinance 2>&1 | tail -10")
    # eksik deps elle tamamla
    deps = ["requests", "multitasking", "platformdirs", "pytz", "frozendict",
            "peewee", "beautifulsoup4", "html5lib", "protobuf", "websockets"]
    for d in deps:
        if not pip_has(d):
            run(f"{sys.executable} -m pip install --only-binary=:all: {d} 2>&1 | tail -5")
    return pip_has("yfinance")


def verify():
    print("=== 7) Dogrulama ===")
    code = (
        "import yfinance as yf; "
        "t = yf.Ticker('AAPL'); "
        "h = t.history(period='5d'); "
        "print('rows:', len(h)); print(h.tail(2))"
    )
    r = run(f"{sys.executable} -c \"{code}\"", timeout=120)
    return r is not None and r.returncode == 0


def main():
    print("yfinance kurulum scripti — Termux/Android uyumlu")
    print(f"Python: {sys.version}")
    print(f"Pip yolu: {sys.executable} -m pip\n")

    if pip_has("yfinance"):
        print("[i] yfinance zaten kurulu, dogrulama yapiliyor...")
        if verify():
            print("\n[OK] yfinance calisiyor.")
            return 0
        print("[!] kurulu ama calismiyor, yeniden kurulum...")

    step_system_deps()
    step_pip_upgrade()
    step_numeric()
    step_lxml()
    step_curl_cffi()
    ok = step_yfinance()

    if ok and verify():
        print("\n[OK] yfinance basariyla kuruldu ve calisiyor.")
        return 0

    print("\n[HATA] yfinance kurulamadi. Manuel kontrol gerekli.")
    print("Ipucu: 'pkg install python-numpy python-pandas' de deneyebilirsin.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
