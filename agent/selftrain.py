# -*- coding: utf-8 -*-
"""Otomatik kendi-modelini-eğitme hattı (LLM bağımlılığını azaltma yolu, 4. adım otomasyonu).

Akış (her adım yeniden başlatılabilir; durum state/selftrain.json):
  idle -> [yeterli 'good' veri + kota] -> veri dışa aktar -> Kaggle özel dataset'ine yükle
       -> Kaggle GPU kernel'i push (scripts/kaggle_train_kernel.py: LoRA -> merge -> GGUF)
       -> bitince indir -> GGUF doğrula -> ~/models'a kur (önceki sürüm yedek) -> llama-server yeniden başlat
       -> HAKEM KAPISI (agent.route_gate): yerel model eval setinde yeterliyse o amaç yerel modele terfi eder,
          değilse hiçbir şey değişmez (DeepSeek kalır).

Neden Kaggle (Colab değil): Colab'ın başsız/otomatik çalıştırma API'si yok (oturum tarayıcıdan, kullanım şartları da
otomasyonu kısıtlar). Kaggle'ın resmi CLI/API'si var, ücretsiz GPU (haftalık kota) verir.

Gereken (bir kerelik): Kaggle hesabı + API token (kaggle.com -> Settings -> API -> Create New Token)
  -> ~/.kaggle/kaggle.json  (ya da KAGGLE_USERNAME + KAGGLE_KEY ortam değişkeni). `pip install kaggle`.
Token ASLA repoya/log'a yazılmaz. Gizlilik: eğitim verisi (maskelenmiş istem/cevaplar) kullanıcının KENDİ
Kaggle hesabında ÖZEL (private) dataset olarak durur.

CLI:  python -m agent.selftrain setup | status | tick | run [--force]
Kapatma: LOS_SELFTRAIN=0.   Telefonda arka planda: agent açılışında maybe_start_background().
Bu dosya hakem sınıfındadır: terfi kararını etkiler; CONFIG.judge_files listesine eklenmesi önerilir (sahibi karar verir).

DENENMEDİ: gerçek Kaggle hesabıyla ve gerçek GPU'yla henüz koşulmadı; kaggle CLI çağrıları sahte çalıştırıcıyla test edildi.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional, Tuple

from config import CONFIG

DATASET_NAME = "los-traces"
KERNEL_NAME = "los-train"
MIN_TRAIN = 200            # bundan az örnekle eğitme (train_lora.py ile aynı)
RETRAIN_DELTA = 300        # önceki eğitimden bu kadar yeni örnek birikmeden tekrar eğitme
MIN_INTERVAL = 3 * 86400   # iki eğitim arası en az süre
CHECK_EVERY = 6 * 3600     # arka plan yoklaması en sık bu aralıkla
POLL_EVERY = 60
TRAIN_TIMEOUT = 6 * 3600
MIN_GGUF_BYTES = 50 * 1024 * 1024   # bundan küçük GGUF şüpheli (testlerde ayarlanabilir)

ROOT = Path(__file__).resolve().parent.parent
Runner = Callable[[list], Tuple[int, str]]


def _dir() -> Path:
    d = CONFIG.state_dir / "selftrain"
    d.mkdir(parents=True, exist_ok=True)
    return d


def state_path() -> Path:
    return _dir() / "state.json"


def log_path() -> Path:
    return _dir() / "selftrain.log"


def models_dir() -> Path:
    return Path(os.environ.get("LOS_MODELS_DIR", str(Path.home() / "models")))


# ----------------------------------------------------------------------------- durum / log
def load_state() -> dict:
    try:
        d = json.loads(state_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(st: dict) -> None:
    p = state_path()
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def log(msg: str) -> None:
    try:
        from tools.distill import redact
        line = f"{time.strftime('%m-%d %H:%M:%S')} {redact(str(msg))}"
    except Exception:
        line = f"{time.strftime('%m-%d %H:%M:%S')} {msg}"
    print(line, file=sys.stderr, flush=True)
    try:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


# ----------------------------------------------------------------------------- kaggle
def _kdir() -> Path:
    return Path(os.environ.get("KAGGLE_CONFIG_DIR", str(Path.home() / ".kaggle")))


def _token() -> str:
    """Yeni biçim API token'ı (KGAT_...): KAGGLE_API_TOKEN ya da ~/.kaggle/access_token. Değeri asla log'lamaz."""
    t = os.environ.get("KAGGLE_API_TOKEN", "").strip()
    if t:
        return t
    try:
        return (_kdir() / "access_token").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def has_auth() -> bool:
    if os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"):
        return True
    try:
        if json.loads((_kdir() / "kaggle.json").read_text(encoding="utf-8")).get("key"):
            return True
    except (OSError, ValueError):
        pass
    return bool(_token())


def creds() -> Optional[str]:
    """Kaggle kullanıcı adını döndür (kimlik doğrulaması varsa), yoksa None. Anahtarı/token'ı asla yazmaz.
    Eski biçim: kaggle.json/ortam değişkeni. Yeni biçim token'da kullanıcı adı yok: state'teki kaggle_user,
    KAGGLE_USERNAME ya da `kaggle config view` çıktısından bulunur."""
    if not has_auth():
        return None
    u = os.environ.get("KAGGLE_USERNAME")
    if u:
        return u
    try:
        d = json.loads((_kdir() / "kaggle.json").read_text(encoding="utf-8"))
        if d.get("username"):
            return d["username"]
    except (OSError, ValueError):
        pass
    u = load_state().get("kaggle_user")
    if u:
        return u
    try:
        import re
        rc, out = RUNNER(["config", "view"])
        m = re.search(r"username\W+([A-Za-z0-9_.-]+)", out or "")
        if rc == 0 and m:
            return m.group(1)
    except Exception:
        pass
    return None


def _default_runner(args: list) -> Tuple[int, str]:
    exe = shutil.which("kaggle")
    if not exe:
        return 127, "kaggle CLI yok (pip install kaggle)"
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=1800)
    except subprocess.TimeoutExpired:
        return 124, "kaggle komutu zaman asimi"
    return r.returncode, (r.stdout + r.stderr).strip()


RUNNER: Runner = _default_runner


def kaggle(*args) -> Tuple[int, str]:
    return RUNNER(list(args))


# ----------------------------------------------------------------------------- koşullar
def train_examples() -> int:
    from agent import route_gate
    return route_gate.readiness()["train_examples"]


def should_train(st: dict, now: Optional[float] = None) -> Tuple[bool, str]:
    now = now or time.time()
    if now < st.get("next_try", 0):
        return False, "hata sonrasi bekleme"
    n = train_examples()
    if n < MIN_TRAIN:
        return False, f"veri yetersiz ({n}/{MIN_TRAIN})"
    last_n = st.get("last_train_examples", 0)
    if last_n and n - last_n < RETRAIN_DELTA:
        return False, f"yeni veri az ({n - last_n}/{RETRAIN_DELTA})"
    if now - st.get("last_train_at", 0) < MIN_INTERVAL:
        return False, "son egitimden bu yana az sure gecti"
    return True, f"{n} ornek hazir"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


# ----------------------------------------------------------------------------- adımlar
def step_upload(st: dict, user: str) -> dict:
    """SFT verisini dışa aktar + doğrula + özel Kaggle dataset'ine yükle."""
    from tools import distill
    sys.path.insert(0, str(ROOT / "scripts"))
    import train_lora
    d = _dir() / "dataset"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    n = distill.export_sft(str(d / "sft.jsonl"))
    train_lora.load_rows(d / "sft.jsonl")           # biçim doğrulaması (bozuksa istisna)
    shutil.copy(ROOT / "scripts" / "train_lora.py", d / "train_lora.py")
    slug = f"{user}/{DATASET_NAME}"
    (d / "dataset-metadata.json").write_text(json.dumps(
        {"title": DATASET_NAME, "id": slug, "licenses": [{"name": "CC0-1.0"}]}), encoding="utf-8")
    rc, _ = kaggle("datasets", "status", slug)
    if rc == 0:
        rc, out = kaggle("datasets", "version", "-p", str(d), "-m", f"{time.strftime('%Y-%m-%d')} n={n}", "-r", "zip")
    else:
        rc, out = kaggle("datasets", "create", "-p", str(d), "-r", "zip")   # varsayılan: özel
    if rc != 0:
        raise RuntimeError(f"dataset yuklenemedi: {out[-300:]}")
    st.update(stage="uploaded", examples=n, dataset=slug)
    return st


def step_push(st: dict, user: str) -> dict:
    k = _dir() / "kernel"
    shutil.rmtree(k, ignore_errors=True)
    k.mkdir(parents=True)
    shutil.copy(ROOT / "scripts" / "kaggle_train_kernel.py", k / "train_kernel.py")
    slug = f"{user}/{KERNEL_NAME}"
    (k / "kernel-metadata.json").write_text(json.dumps({
        "id": slug, "title": KERNEL_NAME, "code_file": "train_kernel.py", "language": "python",
        "kernel_type": "script", "is_private": "true", "enable_gpu": "true", "enable_internet": "true",
        "dataset_sources": [st["dataset"]], "competition_sources": [], "kernel_sources": []}), encoding="utf-8")
    rc, out = kaggle("kernels", "push", "-p", str(k))
    if rc != 0:
        raise RuntimeError(f"kernel push basarisiz: {out[-300:]}")
    st.update(stage="training", kernel=slug, pushed_at=time.time())
    return st


def kernel_state(slug: str) -> str:
    """running | complete | error  (bilinmeyen/ağ hatası -> running: boşuna pes etme)."""
    rc, out = kaggle("kernels", "status", slug)
    o = out.lower()
    if rc != 0:
        return "running"
    if "complete" in o:
        return "complete"
    if "error" in o or "cancel" in o or "fail" in o:
        return "error"
    return "running"


def step_download(st: dict) -> dict:
    out = _dir() / "output"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    rc, msg = kaggle("kernels", "output", st["kernel"], "-p", str(out))
    g = out / "los.gguf"
    if rc != 0 or not g.exists():
        raise RuntimeError(f"cikti indirilemedi: {msg[-300:]}")
    with open(g, "rb") as f:
        magic = f.read(4)
    if magic != b"GGUF":
        raise RuntimeError("indirilen dosya GGUF degil")
    if g.stat().st_size < MIN_GGUF_BYTES:
        raise RuntimeError(f"GGUF suphe uyandiracak kadar kucuk ({g.stat().st_size} bayt)")
    st.update(stage="downloaded", gguf=str(g))
    return st


def _server(cmd: str) -> None:
    sh = ROOT / "scripts" / "local_model.sh"
    subprocess.run(["sh", str(sh), cmd, *([str(models_dir() / "los.gguf")] if cmd == "start" else [])],
                   capture_output=True, text=True, timeout=60)


def _wait_healthy(local, secs: int = 90) -> bool:
    end = time.time() + secs
    while time.time() < end:
        try:
            if local.healthy():
                return True
        except Exception:
            pass
        time.sleep(3)
    return False


def step_install_and_gate(st: dict, local=None, restart: Optional[Callable[[str], None]] = None) -> dict:
    """GGUF'u kur, sunucuyu yeniden başlat, hakem kapısını koş. Sunucu kalkmazsa eski sürüme dön."""
    restart = restart or _server
    md = models_dir()
    md.mkdir(parents=True, exist_ok=True)
    cur, prev = md / "los.gguf", md / "los-prev.gguf"
    ver = md / f"los-{time.strftime('%Y%m%d_%H%M%S')}.gguf"
    shutil.copy2(st["gguf"], ver)
    had_prev = cur.exists()
    if had_prev:
        shutil.copy2(cur, prev)
    shutil.copy2(ver, cur)
    if local is None:
        from agent.local_client import LocalClient
        local = LocalClient()
    restart("stop")
    restart("start")
    if not _wait_healthy(local):
        if had_prev:
            shutil.copy2(prev, cur)
            restart("stop")
            restart("start")
        raise RuntimeError("yeni model sunucusu kalkmadi" + (" (eski surume donuldu)" if had_prev else ""))
    from agent import route_gate
    rep = route_gate.update_routes(local, apply=True)
    st.update(stage="idle", last_train_at=time.time(), last_train_examples=st.get("examples", 0),
              installed=str(ver), gate=rep, fails=0, last_error="")
    log(f"kurulum tamam, kapi raporu: {json.dumps(rep, ensure_ascii=False)}")
    return st


# ----------------------------------------------------------------------------- orkestra
def run(force: bool = False, wait: bool = True, local=None, restart=None, sleep=time.sleep) -> str:
    """Bir sonraki mümkün adımları yürütür. wait=True ise eğitim bitene kadar yoklar. Mesaj döndürür."""
    st = load_state()
    if st.get("lock_pid") and st["lock_pid"] != os.getpid() and _alive(st["lock_pid"]):
        return "baska bir selftrain calisiyor"
    user = creds()
    if not user:
        return "Kaggle kimlik/kullanici adi yok: python -m agent.selftrain setup"
    st["lock_pid"] = os.getpid()
    st["last_check"] = time.time()
    save_state(st)
    try:
        while True:
            stage = st.get("stage", "idle")
            if stage == "idle":
                ok, why = (True, "zorla") if force else should_train(st)
                if not ok:
                    return f"beklemede: {why}"
                log(f"egitim basliyor: {why}")
                st = step_upload(st, user)
            elif stage == "uploaded":
                st = step_push(st, user)
            elif stage == "training":
                s = kernel_state(st["kernel"])
                if s == "complete":
                    st = step_download(st)
                elif s == "error":
                    raise RuntimeError("Kaggle kernel hata verdi (kaggle.com'da kernel logunu incele)")
                elif time.time() - st.get("pushed_at", 0) > TRAIN_TIMEOUT:
                    raise RuntimeError("egitim zaman asimi")
                elif not wait:
                    save_state(st)
                    return "egitim suruyor"
                else:
                    save_state(st)
                    sleep(POLL_EVERY)
                    continue
            elif stage == "downloaded":
                st = step_install_and_gate(st, local=local, restart=restart)
                save_state(st)
                return "tamam: yeni model kuruldu, kapi raporu state'te"
            else:
                st["stage"] = "idle"
            save_state(st)
    except Exception as e:
        fails = st.get("fails", 0) + 1
        st.update(stage="idle", fails=fails, last_error=str(e)[:300],
                  next_try=time.time() + min(6 * 3600 * 2 ** (fails - 1), 4 * 86400))
        log(f"HATA: {e}")
        return f"hata: {e}"
    finally:
        st["lock_pid"] = 0
        save_state(st)


def maybe_start_background() -> bool:
    """Ajan açılışında çağrılır: koşullar uygunsa eğitimi ayrı süreçte başlatır. Asla istisna atmaz, bloklamaz."""
    try:
        if os.environ.get("LOS_SELFTRAIN", "1") == "0" or not creds():
            return False
        st = load_state()
        if st.get("lock_pid") and _alive(st["lock_pid"]):
            return False
        if st.get("stage", "idle") == "idle" and time.time() - st.get("last_check", 0) < CHECK_EVERY:
            return False
        subprocess.Popen([sys.executable, "-m", "agent.selftrain", "run"], cwd=str(ROOT),
                         stdout=open(log_path(), "a"), stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False


# jupytext -> nbformat -> jsonschema -> rpds-py (Rust/maturin) zinciri Termux'ta derlenemiyor. jupytext yalnızca
# Kaggle'ın "task" özelliğinde kullanılır; script kernel push/status/output için gerekmez. Bu yüzden yedek yol: --no-deps.
_KAGGLE_LIGHT_DEPS = ["bleach", "certifi", "packaging", "protobuf", "python-dateutil", "python-dotenv",
                      "python-slugify", "requests", "tqdm", "urllib3", "kagglesdk"]


def install_kaggle() -> Tuple[bool, str]:
    if shutil.which("kaggle"):
        return True, ""
    pip = [sys.executable, "-m", "pip", "install", "-q", "--break-system-packages"]
    r = subprocess.run(pip + ["kaggle"], capture_output=True, text=True)
    if r.returncode == 0 and shutil.which("kaggle"):
        return True, ""
    r1 = subprocess.run(pip + ["--no-deps", "kaggle"], capture_output=True, text=True)
    r2 = subprocess.run(pip + _KAGGLE_LIGHT_DEPS, capture_output=True, text=True)
    if r1.returncode == 0 and r2.returncode == 0 and shutil.which("kaggle"):
        return True, ""
    tail = (r2.stderr or r1.stderr or r.stderr or "").strip().splitlines()[-3:]
    return False, " | ".join(tail)[-300:] or "pip hatasi"


def setup(ask=None, secret=None) -> str:
    """Tek seferlik bağlantı: kaggle paketini kurar, kimlik sorar, güvenli yazar, gerçek çağrıyla doğrular.
    Yeni token (KGAT_...) -> ~/.kaggle/access_token ; eski (kullanıcı adı+anahtar) -> ~/.kaggle/kaggle.json (chmod 600)."""
    import getpass
    ask = ask or input
    secret = secret or getpass.getpass
    ok, why = install_kaggle()
    if not ok:
        return f"kaggle paketi kurulamadi: {why}"
    d = _kdir()
    if not has_auth():
        key = secret("Kaggle token/anahtar (gorunmez): ").strip()
        if not key:
            return "iptal: bos"
        d.mkdir(parents=True, exist_ok=True)
        if key.startswith("KGAT_"):
            f = d / "access_token"
            f.write_text(key, encoding="utf-8")
        else:
            user = ask("Kaggle kullanici adi: ").strip()
            if not user:
                return "iptal: kullanici adi bos"
            f = d / "kaggle.json"
            f.write_text(json.dumps({"username": user, "key": key}), encoding="utf-8")
        os.chmod(f, 0o600)
    rc, out = kaggle("datasets", "list", "--mine")
    if rc != 0:
        return f"baglanti dogrulanamadi (kimlik/ag): {out[-200:]}"
    user = creds()
    if not user:
        user = ask("Kaggle kullanici adin (kaggle.com/<ad>): ").strip()
        if not user:
            return "iptal: kullanici adi bos"
        st = load_state()
        st["kaggle_user"] = user
        save_state(st)
    return f"Kaggle baglandi ({user}). Egitim veri yeterli olunca kendiliginden baslar."


def status() -> dict:
    st = load_state()
    try:
        n = train_examples()
    except Exception:
        n = -1
    return {"stage": st.get("stage", "idle"), "kaggle_kimlik": has_auth(), "egitim_ornegi": n,
            "gerekli": MIN_TRAIN, "son_egitim": st.get("last_train_at", 0), "hata": st.get("last_error", ""),
            "son_kapi_raporu": st.get("gate", []),
            "kurulum": "" if creds() else "kaggle.com -> Settings -> API -> Create New Token; ~/.kaggle/kaggle.json; pip install kaggle"}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["status"]:
        print(json.dumps(status(), ensure_ascii=False, indent=2))
    elif a[:1] == ["setup"]:
        print(setup())
    elif a[:1] in (["run"], ["tick"]):
        print(run(force="--force" in a, wait=a[:1] == ["run"]))
    else:
        print("kullanim: python -m agent.selftrain setup | status | tick | run [--force]")
        sys.exit(2)
