# -*- coding: utf-8 -*-
"""OTO-ÇEKME — Termux, git'teki (claude/continue) değişiklikleri kendiliğinden alır; kullanıcı yalnız sayfayı yeniler.

  step()         : fetch → geride mi? → ajan boştaysa `pull --rebase --autostash` (çatışmada rebase iptal, yerel iş korunur)
  start(...)     : arka plan izleyici (varsayılan 30 sn). Python kodu (agent/ tools/ ana dosyalar) değiştiyse, kod derlenip
                   içe aktarılabiliyorsa ve ajan boştaysa sunucu KENDİNİ yeniden başlatır (os.execv); bozuk kod ASLA yüklenmez.
Sayfa/şablon (HTML) her istekte diskten okunur: yeniden başlatma gerekmeden yenileyince görünür.
LOS_AUTOPULL=0 kapatır. Yalnız BRANCH'teyken çalışır; token livesync (state/gh_token) üzerinden, yalnız http.extraHeader."""
import os
import subprocess
import sys
import threading
import time

from agent import livesync as LS

RESTART_PREFIX = ("agent/", "tools/")
RESTART_FILES = {"losmanchos.py", "config.py", "guard.py", "selfheal.py"}


def _out(r):
    return (r.stdout or "").strip()


def needs_restart(files):
    """Çalışan süreci etkileyen .py değişikliği var mı (testler/scriptler hariç)."""
    for f in files:
        if f.endswith(".py") and (f in RESTART_FILES or f.startswith(RESTART_PREFIX)):
            return True
    return False


def _loadable(files):
    """Değişen .py dosyaları derleniyor ve sunucu modülleri içe aktarılıyor mu? -> (ok, mesaj)"""
    root = str(LS._root())
    py = [f for f in files if f.endswith(".py") and os.path.exists(os.path.join(root, f))]
    if py:
        r = subprocess.run([sys.executable, "-m", "py_compile", *py], cwd=root, capture_output=True, text=True, timeout=60)
        if r.returncode:
            return False, "derleme hatası: " + (r.stderr or r.stdout)[-160:]
    r = subprocess.run([sys.executable, "-c", "import losmanchos, agent.webterm"], cwd=root, capture_output=True, text=True, timeout=90)
    if r.returncode:
        return False, "içe aktarma hatası: " + (r.stderr or r.stdout)[-160:]
    return True, ""


def step(busy=False):
    """Bir tur. -> {action: nochange|wait|skipped|pulled|conflict|error, msg, files, restart}"""
    res = {"action": "nochange", "msg": "", "files": [], "restart": False}
    f = LS._git("fetch", "-q", "origin", LS.BRANCH, auth=True, timeout=40)
    if f.returncode:
        return dict(res, action="error", msg="fetch: " + LS._redact(f.stderr or "")[:120])
    br = _out(LS._git("rev-parse", "--abbrev-ref", "HEAD"))
    if br != LS.BRANCH:
        return dict(res, action="skipped", msg="dal %s (yalnız %s çekilir)" % (br, LS.BRANCH))
    behind = _out(LS._git("rev-list", "--count", "HEAD..origin/" + LS.BRANCH))
    if not behind.isdigit() or int(behind) == 0:
        return res
    if busy:
        return dict(res, action="wait", msg="%s yeni commit var; ajan meşgul" % behind)
    old = _out(LS._git("rev-parse", "HEAD"))
    p = LS._git("pull", "--rebase", "--autostash", "-q", "origin", LS.BRANCH, auth=True, timeout=90)
    if p.returncode:
        LS._git("rebase", "--abort")
        return dict(res, action="conflict", msg="çekilemedi (yerel iş korundu): " + LS._redact(p.stderr or p.stdout or "")[:140])
    files = [x for x in _out(LS._git("diff", "--name-only", old, "HEAD")).splitlines() if x]
    return dict(res, action="pulled", msg="%s commit alındı (%d dosya)" % (behind, len(files)), files=files, restart=needs_restart(files))


def restart_self():
    """Aynı argümanlarla süreci yerinde yeniden başlatır (dönmez)."""
    sys.stdout.flush()
    os.execv(sys.executable, [sys.executable] + sys.argv)


def start(is_busy, say, every=30, restart=restart_self):
    """Arka plan izleyici. say(str) ekrana yazar. Yeniden başlatma yalnız ajan boştayken ve kod yüklenebilirse."""
    if os.environ.get("LOS_AUTOPULL", "1") == "0":
        return None
    state = {"pending": None}

    def loop():
        while True:
            time.sleep(every)
            try:
                r = step(is_busy())
                if r["action"] == "pulled":
                    say("\n⬇ git: %s\n" % r["msg"])
                    if r["restart"]:
                        state["pending"] = r["files"]
                elif r["action"] in ("conflict", "error") and r["msg"] != state.get("last"):
                    state["last"] = r["msg"]
                    say("\n⬇ git (oto-çekme): %s\n" % r["msg"])
                if state["pending"] and not is_busy():
                    ok, why = _loadable(state["pending"])
                    if ok:
                        say("\n♻ yeni kod yüklendi, sunucu yeniden başlıyor (sayfayı yenile)…\n")
                        time.sleep(1)
                        restart()
                    else:
                        say("\n⚠ yeni kod yüklenemedi, ESKİ kodla devam: %s\n" % why)
                    state["pending"] = None
            except Exception:  # noqa: BLE001 — izleyici asla düşmesin
                pass

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t
