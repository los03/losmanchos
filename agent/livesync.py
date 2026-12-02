# -*- coding: utf-8 -*-
"""Canlı git senkronu — ajanın Termux'ta yaptığı HER ŞEY anında claude/continue'ya gider.

sync(): work/ çıktılarını live/'a yansıt → git add -A → hakem dosyaları + sır kalıplarını ÇIKAR →
kod değiştiyse py_compile (+ varsa hızlı test) kapısı → commit → pull --rebase → push (force YOK).
Token yalnız http.extraHeader ile (URL'ye/loga yazılmaz): GH_TOKEN env ya da state/gh_token (0600).
live/log.md: her görevin redakte tek satırı — başka oturum "ne yapmış" buradan görür."""
import base64
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from config import CONFIG

BRANCH = "claude/continue"
USER = "los03"
MIRROR_EXT = {".py", ".sh", ".md", ".txt", ".json", ".csv", ".html", ".svg", ".js", ".css", ".yml", ".yaml", ".png", ".jpg"}
MIRROR_MAX = 1_000_000          # dosya başına bayt
MIRROR_FILES = 20               # sync başına en çok yeni/değişen dosya
_SECRET_NAME = re.compile(r"(^|/)(\.env[^/]*|state/.*|.*token.*\.(txt|json)|.*\.(pem|key)|id_rsa.*)$", re.I)
_lock = threading.Lock()


def _root() -> Path:
    return Path(CONFIG.base_dir)


def token() -> str:
    t = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if not t:
        try:
            t = (Path(CONFIG.state_dir) / "gh_token").read_text(encoding="utf-8").strip()
        except OSError:
            t = ""
    return t


def save_token(t: str) -> None:
    """state/gh_token (0600, gitignored) — bir kez yazılır, sonraki oturumlar kullanır."""
    p = Path(CONFIG.state_dir) / "gh_token"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t.strip(), encoding="utf-8")
    try:
        p.chmod(0o600)
    except OSError:
        pass


def _git(*a, auth=False, timeout=120):
    pre = ["-c", f"user.name={USER}", "-c", f"user.email={USER}@users.noreply.github.com"]
    t = token() if auth else ""
    if t:
        b = base64.b64encode(f"{USER}:{t}".encode()).decode()
        pre += ["-c", f"http.extraHeader=Authorization: Basic {b}"]
    try:
        return subprocess.run(["git", *pre, *a], cwd=str(_root()), capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(a, 1, "", str(e))


def _redact(s: str) -> str:
    try:
        from tools.distill import redact
        return redact(s)
    except Exception:
        return re.sub(r"gh[pousr]_[A-Za-z0-9]{20,}", "***", s or "")


# ── work/ → live/ yansıtma ────────────────────────────────────────────────
def mirror_work(limit: int = MIRROR_FILES) -> list:
    """work_dir'deki küçük metin/görsel çıktıları repo/live/work/ altına kopyala (yeni/değişen, en çok `limit`)."""
    src, dst = Path(CONFIG.work_dir), _root() / "live" / "work"
    copied = []
    if not src.is_dir():
        return copied
    files = []
    for p in src.rglob("*"):
        try:
            if p.is_file() and p.suffix.lower() in MIRROR_EXT and p.stat().st_size <= MIRROR_MAX \
                    and "__pycache__" not in p.parts and not _SECRET_NAME.search(p.relative_to(src).as_posix()):
                files.append(p)
        except OSError:
            continue
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for p in files:
        rel = p.relative_to(src)
        d = dst / rel
        try:
            if d.exists() and d.stat().st_size == p.stat().st_size and d.read_bytes() == p.read_bytes():
                continue
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, d)
            copied.append(rel.as_posix())
        except OSError:
            continue
        if len(copied) >= limit:
            break
    return copied


# ── görev günlüğü ─────────────────────────────────────────────────────────
def log_line(cmd: str, ok: bool, note: str = "") -> None:
    """live/log.md'ye tek satır (redakte). Hata asla sızmaz."""
    try:
        p = _root() / "live" / "log.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            p.write_text("# live/log.md — ajanın Termux'ta yaptıkları (otomatik, redakte)\n\n", encoding="utf-8")
        one = _redact(" ".join((cmd or "").split()))[:140]
        extra = (" · " + _redact(" ".join(note.split()))[:120]) if note else ""
        with p.open("a", encoding="utf-8") as f:
            f.write(f"- {time.strftime('%Y-%m-%d %H:%M:%S')} {'✓' if ok else '✗'} `{one}`{extra}\n")
    except Exception:
        pass


# ── ana akış ──────────────────────────────────────────────────────────────
def _forbidden(name: str) -> bool:
    return name in set(CONFIG.judge_files) or bool(_SECRET_NAME.search(name))


def _staged() -> list:
    return [x for x in _git("diff", "--cached", "--name-only").stdout.splitlines() if x]


def _gate(files: list, run_tests: bool):
    """Kod değiştiyse: py_compile; tests/ varsa hızlı test. (ok, mesaj)"""
    py = [f for f in files if f.endswith(".py")]
    for f in py:
        try:
            compile((_root() / f).read_bytes(), f, "exec")          # bellekte; .pyc yazmaz
        except (SyntaxError, ValueError, OSError) as e:
            return False, f"sözdizimi hatası: {f}: {_redact(str(e))[:120]}"
    if py and run_tests and (_root() / "tests").is_dir():
        try:
            r = subprocess.run(["python", "-m", "agent.hizli", "test"], cwd=str(_root()), capture_output=True,
                               text=True, timeout=280)
            if r.returncode != 0:
                return False, "hızlı test kırmızı: " + " ".join((r.stdout or r.stderr).split()[-25:])[:200]
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, f"test koşulamadı: {e}"
    return True, ""


def _push() -> bool:
    for i in range(4):
        _git("pull", "--rebase", "--autostash", "-q", "origin", BRANCH, auth=True)
        if _git("push", "-q", "origin", f"HEAD:{BRANCH}", auth=True, timeout=180).returncode == 0:
            return True
        if _git("status", "--porcelain=v1", "-b").stdout.find("rebase") >= 0:
            _git("rebase", "--abort")
        time.sleep(1 + i)
    return False


def sync(msg: str = "", run_tests: bool = True) -> dict:
    """{'action': pushed|nochange|gated|skip|error, 'msg': ...}. Eşzamanlı çağrılar sıraya girer."""
    with _lock:
        br = _git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        if br != BRANCH:
            return {"action": "skip", "msg": f"dal {br!r} ≠ {BRANCH}"}
        if not token():
            return {"action": "skip", "msg": "token yok (GH_TOKEN ya da state/gh_token)"}
        mirror_work()
        _git("add", "-A")
        out = []
        for f in _staged():
            if _forbidden(f):
                _git("reset", "-q", "HEAD", "--", f)
                out.append(f)
        staged = _staged()
        note = (" (hariç: " + ", ".join(out[:4]) + ")") if out else ""
        if staged:
            ok, why = _gate(staged, run_tests)
            if not ok:
                _git("reset", "-q")
                return {"action": "gated", "msg": "push YOK — " + why + note}
            label = _redact(" ".join((msg or "").split()))[:60] or f"{len(staged)} dosya"
            c = _git("commit", "-q", "-m", f"live: {label}")
            if c.returncode != 0:
                return {"action": "error", "msg": "commit: " + _redact((c.stderr or c.stdout))[:150]}
        _git("fetch", "-q", "origin", BRANCH, auth=True)
        ahead = _git("rev-list", "--count", f"origin/{BRANCH}..HEAD").stdout.strip()
        if not staged and ahead in ("", "0"):
            return {"action": "nochange", "msg": "değişiklik yok" + note}
        if _push():
            return {"action": "pushed", "msg": f"canlı: {_git('rev-parse', '--short', 'HEAD').stdout.strip()} ({len(staged)} dosya){note}"}
        return {"action": "error", "msg": "push başarısız (ağ/çakışma) — değişiklik yerelde, bir sonraki turda tekrar denenecek"}


def start_watcher(is_busy, say, every: int = 45):
    """Boştayken (ve değişiklik varsa) sync; evrimin yerel commit'leri de gider. say(str) → ekrana."""
    def loop():
        while True:
            time.sleep(every)
            try:
                if is_busy():
                    continue
                r = sync("oto", run_tests=False)
                if r["action"] in ("pushed", "gated", "error"):
                    say(f"\n🔄 git (oto): {r['msg']}\n")
            except Exception:
                pass
    threading.Thread(target=loop, daemon=True).start()
