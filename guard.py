#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LOS bekçisi: losmanchos.py'yi alt süreçte çalıştırır, çökerse programı ayakta tutar.

Çökme basamakları (aynı hata imzası için):
  1. ilk çökme   -> yeniden başlat
  2. tekrar      -> LLM ile onarım dene (branch'te değil, dosyada; testler geçerse commit)
  3. onarılamadı -> çöken sürümü `crashed/<zaman>` branch'ine sakla, `los-good` etiketine dön
Takılma (hang): alt süreç `agent/heartbeat` ile "busy" der ve LOS_GUARD_HANG saniye
yeni atış gelmezse guard yığın dökümü ister (SIGUSR1), süreci öldürür ve çökme gibi işler.
Her adım HANDOFF.md'ye yazılır; sonraki oturum ne olduğunu repodan okur.

Sadece stdlib. Çalıştır: python guard.py [losmanchos argümanları]
Env: LOS_GUARD_LLM=0 (onarım kapalı) · LOS_GUARD_ROLLBACK=0 · LOS_GUARD_MAX=6 · LOS_GUARD_GOOD_AFTER=90 · LOS_GUARD_HANG=600
"""
import os
import re
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

BASE = Path(__file__).resolve().parent
TARGET = os.environ.get("LOS_GUARD_TARGET", "losmanchos.py")
GOOD_TAG = "los-good"
GOOD_AFTER = int(os.environ.get("LOS_GUARD_GOOD_AFTER", "90"))
HANG_SECS = float(os.environ.get("LOS_GUARD_HANG", "600"))  # 0 = kapalı
HEARTBEAT = BASE / "state" / "heartbeat.json"
MAX_CRASHES = int(os.environ.get("LOS_GUARD_MAX", "6"))
USE_LLM = os.environ.get("LOS_GUARD_LLM", "1") != "0"
ROLLBACK = os.environ.get("LOS_GUARD_ROLLBACK", "1") != "0"
SMOKE = os.environ.get(
    "LOS_GUARD_SMOKE",
    "import sys; from agent.self_test import smoke_test as s; r = s(); print(r['errors']); sys.exit(0 if r['ok'] else 1)",
)
CRASH_DIR = BASE / "state" / "crash"
# LLM'in dokunmaması gereken (onarımın kendisi bunlara dayanır) dosyalar
NO_LLM_FIX = ("guard.py", "selfheal.py", "config.py", "agent/client.py", "agent/handoff.py",
              "agent/self_test.py", "agent/evolution_gate.py", "agent/test_runner.py")


def say(msg):
    print(f"\n🛡  guard: {msg}", file=sys.stderr, flush=True)


def git(*args):
    r = subprocess.run(["git", "-c", "user.name=los03", "-c", "user.email=34426628+los03@users.noreply.github.com", *args],
                       cwd=str(BASE), capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def _load_handoff():
    """BASE altındaki agent/handoff.py'yi dosya yolundan yükle (başka kopya karışmasın)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("los_handoff", BASE / "agent" / "handoff.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def handoff_note(msg):
    try:
        _load_handoff().note(msg)
    except Exception:
        pass


def tree_clean():
    """HANDOFF.md notları (guard/evrim yazar) temizliği bozmaz."""
    out = git("status", "--porcelain", "--untracked-files=no")[1]
    return all(ln[3:].strip() == "HANDOFF.md" for ln in out.splitlines() if ln.strip())


def mark_good(why=""):
    if tree_clean():
        git("tag", "-f", GOOD_TAG, "HEAD")
        return True
    return False


def ensure_good_tag():
    """Etiket yoksa ve sürüm ayağa kalkıyorsa (smoke) ilk etiketi at."""
    if git("rev-parse", "-q", "--verify", f"refs/tags/{GOOD_TAG}")[0] == 0:
        return
    r = subprocess.run([sys.executable, "-c", SMOKE], cwd=str(BASE), capture_output=True, text=True, timeout=90)
    if r.returncode == 0 and mark_good():
        say("ilk bilinen-iyi sürüm işaretlendi (los-good)")


def signature(tail):
    text = "\n".join(tail)
    if "Current thread" in text or "Thread 0x" in text:
        return hang_signature(tail)
    frames = re.findall(r'File "([^"]+)", line (\d+)', text)
    last = [ln for ln in text.strip().split("\n") if ln.strip()][-1:] or ["?"]
    where = f"{Path(frames[-1][0]).name}:{frames[-1][1]}" if frames else "?"
    return f"{where}|{last[0][:100]}"


def hang_signature(tail):
    """faulthandler dökümü: ilk 'Current thread' bloğunun EN ÜST (en yeni) çerçevesi."""
    text = "\n".join(tail)
    i = text.find("Current thread")
    block = text[i:] if i >= 0 else text
    m = re.search(r'File "([^"]+)", line (\d+)(?: in (\S+))?', block)
    if not m:
        return "HANG|?"
    return f"HANG|{Path(m.group(1)).name}:{m.group(2)} in {m.group(3) or '?'}"


def _hang_frame_file(tail):
    """Takılmada repo içindeki en yeni çerçevenin dosyası (döküm en yeniden eskiye)."""
    text = "\n".join(tail)
    i = text.find("Current thread")
    for path, _ in re.findall(r'File "([^"]+)", line (\d+)', text[i:] if i >= 0 else text):
        try:
            rel = Path(path).resolve().relative_to(BASE).as_posix()
        except ValueError:
            continue
        if not rel.startswith(("state/", ".git/")) and rel.endswith(".py"):
            return rel
    return ""


def is_hung(hb, pid, now=None, limit=None):
    """Kalp atışı dosyasına göre takıldı mı? Sadece busy ve bu pid için."""
    limit = HANG_SECS if limit is None else limit
    if not hb or limit <= 0 or hb.get("pid") != pid or hb.get("state") != "busy":
        return False
    return ((now or time.time()) - float(hb.get("ts", 0))) > limit


def _kill_hung(proc):
    import signal
    try:
        proc.send_signal(signal.SIGUSR1)  # heartbeat.py -> faulthandler yığın dökümü
        time.sleep(1.5)
    except Exception:
        pass
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()


def failing_file(tail):
    if any("Current thread" in ln for ln in tail):
        return _hang_frame_file(tail)
    """Traceback'teki repo içindeki son dosya (state/ ve site-packages hariç)."""
    for path, _ in reversed(re.findall(r'File "([^"]+)", line (\d+)', "\n".join(tail))):
        try:
            rel = Path(path).resolve().relative_to(BASE).as_posix()
        except ValueError:
            continue
        if not rel.startswith(("state/", ".git/")) and rel.endswith(".py"):
            return rel
    return ""


def run_once(args):
    """(rc, tail, süre, takıldı_mı)"""
    try:
        HEARTBEAT.parent.mkdir(parents=True, exist_ok=True)
        HEARTBEAT.unlink()
    except Exception:
        pass
    env = {**os.environ, "LOS_HEARTBEAT": str(HEARTBEAT)}
    proc = subprocess.Popen([sys.executable, "-u", str(BASE / TARGET), *args],
                            cwd=str(BASE), stderr=subprocess.PIPE, text=True, errors="replace", env=env)
    tail = deque(maxlen=80)

    def tee():
        for line in proc.stderr:
            sys.stderr.write(line)
            sys.stderr.flush()
            tail.append(line.rstrip("\n"))
    t = threading.Thread(target=tee, daemon=True)
    t.start()
    started = time.time()
    timer = threading.Timer(GOOD_AFTER, lambda: proc.poll() is None and mark_good())
    timer.daemon = True
    timer.start()
    hung = threading.Event()

    def watch():
        import json
        while proc.poll() is None:
            time.sleep(min(5.0, max(0.2, HANG_SECS / 10)))
            try:
                hb = json.loads(HEARTBEAT.read_text(encoding="utf-8"))
            except Exception:
                hb = None
            if proc.poll() is None and is_hung(hb, proc.pid):
                say(f"takıldı: {HANG_SECS:.0f}s ilerleme yok ({hb.get('where', '')[:60]}), durduruluyor")
                hung.set()
                _kill_hung(proc)
                return
    if HANG_SECS > 0:
        threading.Thread(target=watch, daemon=True).start()
    try:
        rc = proc.wait()
    except KeyboardInterrupt:
        try:
            rc = proc.wait(timeout=10)
        except Exception:
            proc.kill()
            rc = 130
    timer.cancel()
    t.join(timeout=2)
    return rc, list(tail), time.time() - started, hung.is_set()


def save_report(rc, tail, sig):
    try:
        CRASH_DIR.mkdir(parents=True, exist_ok=True)
        p = CRASH_DIR / (time.strftime("%Y%m%d_%H%M%S") + ".txt")
        _, head = git("rev-parse", "--short", "HEAD")
        p.write_text(f"rc={rc}\nsig={sig}\nhead={head}\n\n" + "\n".join(tail), encoding="utf-8")
    except Exception:
        pass


SYS = ("Sen kıdemli bir Python geliştiricisisin. Verilen traceback'e göre dosyadaki hatayı DÜZELT. "
       "Sadece gerekli minimum değişikliği yap, mevcut işlevi bozma. "
       "Cevabı yalnızca tek bir ```python ... ``` bloğunda TÜM dosya olarak ver, başka açıklama yazma.")


def ask_fix(prompt):
    sys.path.insert(0, str(BASE))
    import selfheal  # DeepSeek oturumunu kullanır (state/token)
    return selfheal.llm([{"role": "system", "content": SYS}, {"role": "user", "content": prompt}])


def _verify():
    """Düzeltme sonrası: smoke import + pytest. (pytest yoksa/test yoksa geçer)"""
    r = subprocess.run([sys.executable, "-c", SMOKE], cwd=str(BASE), capture_output=True, text=True, timeout=90)
    if r.returncode != 0:
        return False, "smoke: " + (r.stdout + r.stderr)[-300:]
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x"], cwd=str(BASE),
                       capture_output=True, text=True, timeout=180)
    if r.returncode in (0, 5) or "No module named pytest" in r.stderr:
        return True, ""
    return False, "pytest: " + (r.stdout + r.stderr)[-300:]


def repair(sig, rel, tail):
    """LLM ile tek dosya onarımı. Başarılıysa commit eder, değilse dosyayı geri alır."""
    if not USE_LLM or not rel or rel in NO_LLM_FIX:
        return False
    path = BASE / rel
    try:
        src = path.read_text(encoding="utf-8")
        prompt = (f"DOSYA: {rel}\nHATA (son satırlar):\n" + "\n".join(tail[-25:]) +
                  "\n\nMEVCUT DOSYA:\n```python\n" + src + "\n```")
        m = re.search(r"```(?:python)?\s*\n(.*?)```", ask_fix(prompt) or "", re.S)
        if not m:
            return False
        new = m.group(1).strip() + "\n"
        if len(new) < 0.6 * len(src):
            say("LLM dosyayı kısaltmış, reddedildi")
            return False
        compile(new, rel, "exec")
        path.write_text(new, encoding="utf-8")
        ok, why = _verify()
        if not ok:
            git("checkout", "--", rel)
            say(f"onarım testten geçmedi, geri alındı: {why[:120]}")
            return False
        git("add", rel)
        git("commit", "-m", f"guard: otomatik düzeltme {rel} ({sig[:80]})")
        handoff_note(f"guard otomatik düzeltti: {rel} ← {sig[:80]}")
        say(f"onarıldı ve commit edildi: {rel}")
        return True
    except Exception as e:
        git("checkout", "--", rel)
        say(f"onarım hatası: {e}")
        return False


def rollback(sig):
    """Çöken sürümü crashed/<ts> branch'ine sakla, los-good'a dön."""
    if not ROLLBACK:
        return False
    rc, good = git("rev-parse", "-q", "--verify", f"refs/tags/{GOOD_TAG}^{{commit}}")
    if rc != 0:
        say("los-good etiketi yok, geri dönülemiyor")
        return False
    _, head = git("rev-parse", "HEAD")
    if head == good and tree_clean():
        say("kod zaten bilinen-iyi sürümde; sorun ortamda olabilir (token, ağ, paket)")
        return False
    _, branch = git("rev-parse", "--abbrev-ref", "HEAD")
    save = "crashed/" + time.strftime("%Y%m%d_%H%M%S")
    hf = BASE / "HANDOFF.md"
    try:
        notes = hf.read_text(encoding="utf-8")  # reset --hard notları silmesin
    except Exception:
        notes = None
    git("checkout", "-q", "-b", save)
    git("add", "-A")
    git("commit", "-q", "-m", f"çökme anı: {sig[:120]}")
    if branch and branch != "HEAD":
        git("checkout", "-q", branch)
    git("reset", "--hard", good)
    if notes is not None:
        try:
            hf.write_text(notes, encoding="utf-8")
        except Exception:
            pass
    handoff_note(f"ÇÖKME {sig[:100]} → los-good'a geri alındı; çöken sürüm `{save}` branch'inde, incele/düzelt")
    say(f"los-good'a dönüldü. Çöken sürüm saklandı: {save}")
    return True


def main():
    args = sys.argv[1:]
    try:
        open_work = _load_handoff().status_text()
        if open_work:
            say("YARIM İŞ VAR (HANDOFF.md):\n" + open_work)
    except Exception:
        pass
    try:
        ensure_good_tag()
    except Exception:
        pass
    seen, total, repaired = {}, 0, set()
    while True:
        rc, tail, secs, hung = run_once(args)
        text = "\n".join(tail)
        if hung:
            rc = 124
        if rc == 0:
            mark_good()
            return 0
        crashed = hung or "Traceback (most recent call last)" in text or (rc < 0 and rc not in (-2, -15))
        if rc in (130, -2, -15) or not crashed:
            return rc if rc >= 0 else 1
        sig = signature(tail)
        rel = failing_file(tail)
        save_report(rc, tail, sig)
        total += 1
        seen[sig] = seen.get(sig, 0) + 1
        if total > MAX_CRASHES:
            say(f"{MAX_CRASHES} çökme oldu, duruyorum. Rapor: state/crash/")
            handoff_note(f"guard durdu: {MAX_CRASHES} çökme, son hata {sig[:100]}")
            return 1
        say(f"{'takıldı' if hung else 'çöktü'} (rc={rc}, {secs:.0f}s) {sig[:90]}")
        if hung:
            handoff_note(f"TAKILMA {sig[:100]} (rapor state/crash/)")
        if seen[sig] == 1:
            say("yeniden başlatılıyor...")
            time.sleep(1)
            continue
        if sig not in repaired:
            repaired.add(sig)
            say(f"aynı hata tekrar etti, onarım deneniyor: {rel or '?'}")
            if repair(sig, rel, tail):
                seen.pop(sig, None)
                continue
        if rollback(sig):
            seen.clear()
            repaired.clear()
            continue
        say("kurtarma başarısız. Rapor: state/crash/")
        return 1


if __name__ == "__main__":
    sys.exit(main())
