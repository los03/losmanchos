#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LOS bekçisi: losmanchos.py'yi alt süreçte çalıştırır, çökerse programı ayakta tutar.

Çökme basamakları (aynı hata imzası için):
  1. ilk çökme   -> yeniden başlat
  2. tekrar      -> LLM ile onarım dene (branch'te değil, dosyada; testler geçerse commit)
  3. onarılamadı -> çöken sürümü `crashed/<zaman>` branch'ine sakla, `los-good` etiketine dön
Her adım HANDOFF.md'ye yazılır; sonraki oturum ne olduğunu repodan okur.

Sadece stdlib. Çalıştır: python guard.py [losmanchos argümanları]
Env: LOS_GUARD_HANG=600 (sn, 0=kapalı) · LOS_GUARD_LLM=0 (onarım kapalı) · LOS_GUARD_ROLLBACK=0 · LOS_GUARD_MAX=6 · LOS_GUARD_GOOD_AFTER=90
"""
import os
import re
import signal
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
MAX_CRASHES = int(os.environ.get("LOS_GUARD_MAX", "6"))
USE_LLM = os.environ.get("LOS_GUARD_LLM", "1") != "0"
ROLLBACK = os.environ.get("LOS_GUARD_ROLLBACK", "1") != "0"
SMOKE = os.environ.get(
    "LOS_GUARD_SMOKE",
    "import sys; from agent.self_test import smoke_test as s; r = s(); print(r['errors']); sys.exit(0 if r['ok'] else 1)",
)
HANG_AFTER = int(os.environ.get("LOS_GUARD_HANG", "600"))  # sn; 0 = hang izleme kapalı
HB_FILE = BASE / "state" / "heartbeat"
CRASH_DIR = BASE / "state" / "crash"
# LLM'in dokunmaması gereken (onarımın kendisi bunlara dayanır) dosyalar
NO_LLM_FIX = ("guard.py", "selfheal.py", "config.py", "agent/client.py", "agent/handoff.py", "agent/heartbeat.py",
              "agent/self_test.py", "agent/evolution_gate.py", "agent/test_runner.py")


def say(msg):
    print(f"\n🛡  guard: {msg}", file=sys.stderr, flush=True)


def git(*args):
    r = subprocess.run(["git", "-c", "user.name=losmanchos", "-c", "user.email=local@local", *args],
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
    return git("status", "--porcelain", "--untracked-files=no")[1] == ""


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
    frames = re.findall(r'File "([^"]+)", line (\d+)', text)
    last = [ln for ln in text.strip().split("\n") if ln.strip()][-1:] or ["?"]
    where = f"{Path(frames[-1][0]).name}:{frames[-1][1]}" if frames else "?"
    return f"{where}|{last[0][:100]}"


def failing_file(tail):
    """Traceback'teki repo içindeki son dosya (state/ ve site-packages hariç)."""
    for path, _ in reversed(re.findall(r'File "([^"]+)", line (\d+)', "\n".join(tail))):
        try:
            rel = Path(path).resolve().relative_to(BASE).as_posix()
        except ValueError:
            continue
        if not rel.startswith(("state/", ".git/")) and rel.endswith(".py"):
            return rel
    return ""


def hb_state():
    """Heartbeat dosyası -> (durum, yaş sn) ; yoksa (None, None)."""
    try:
        st, ts = HB_FILE.read_text().split()
        return st, time.time() - float(ts)
    except Exception:
        return None, None


def is_hung(limit=None):
    """busy durumunda limit sn'den uzun süredir damga yoksa True. idle (girdi bekleme) hang değil."""
    limit = HANG_AFTER if limit is None else limit
    if limit <= 0:
        return False
    st, age = hb_state()
    return st == "busy" and age is not None and age > limit


STALL_GAP = 15.0  # guard'ın kendi yoklama döngüsü bundan uzun durduysa (uyku/dondurma) sayaç sıfırlanır


class HbWatch:
    """Heartbeat dosyasını DUVAR SAATİNE değil, 'içerik en son ne zaman değişti' (monotonic) ölçüsüne göre izler.

    Neden: ajan damgası time.time() ile yazılır. Telefon uykuya/dondurmaya girip uyanınca duvar saati
    sıçrar; guard hemen yoklar, ajan henüz beat atamamıştır -> sahte 'takıldı'. Burada yaş, guard'ın
    kendi gözlemiyle ölçülür ve guard'ın yoklaması uzun süre durmuşsa sayaç sıfırlanır.
    """

    def __init__(self):
        now = time.monotonic()
        self.raw = None
        self.changed = now
        self.last_poll = now

    def check(self, limit=None):
        """-> (hung: bool, yaş sn, ham dosya içeriği)"""
        limit = HANG_AFTER if limit is None else limit
        now = time.monotonic()
        if now - self.last_poll > STALL_GAP:
            self.changed = now  # guard donmuştu: ajan da donmuş olabilir, yeniden say
        self.last_poll = now
        try:
            raw = HB_FILE.read_text()
        except Exception:
            raw = None
        if raw != self.raw:
            self.raw = raw
            self.changed = now
        age = now - self.changed
        st = raw.split()[0] if raw and raw.split() else None
        hung = limit > 0 and st == "busy" and age > limit
        return hung, age, raw


def hang_traceback(dump, age):
    """faulthandler dökümünü (en yeni çağrı önce) imza/onarım için sahte traceback'e çevir.
    Son döküm içinde 'Current thread' bloğu (yoksa ilk blok) kullanılır."""
    starts = [i for i, ln in enumerate(dump) if ln.startswith(("Current thread", "Thread "))]
    cur = [i for i in starts if dump[i].startswith("Current thread")]
    begin = (cur or starts or [0])[-1] if cur else (starts[0] if starts else 0)
    frames = []
    for ln in dump[begin + 1:]:
        if ln.startswith(("Current thread", "Thread ")):
            break
        m = re.match(r'\s+File "([^"]+)", line (\d+) in (\S+)', ln)
        if m:
            frames.append(m.groups())
    out = ["Traceback (most recent call last):"]
    for path, line, fn in reversed(frames):
        out.append(f'  File "{path}", line {line}, in {fn}')
    out.append(f"HangError: {int(age)} sn heartbeat yok (takıldı)")
    return out


def kill_hung(proc, tail, age):
    """SIGUSR1 ile yığın dök, sonra SIGTERM -> SIGKILL. Sahte traceback döndür."""
    mark = len(tail)
    try:
        proc.send_signal(signal.SIGUSR1)
        time.sleep(1.5)
    except Exception:
        pass
    dump = list(tail)[-60:] if mark else []
    tb = hang_traceback(dump, age)
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
        proc.wait()
    return tb


def run_once(args):
    try:
        HB_FILE.parent.mkdir(parents=True, exist_ok=True)
        HB_FILE.unlink()
    except Exception:
        pass
    env = {**os.environ, "LOS_HEARTBEAT": str(HB_FILE)}
    proc = subprocess.Popen([sys.executable, "-u", str(BASE / TARGET), *args],
                            cwd=str(BASE), env=env, stderr=subprocess.PIPE, text=True, errors="replace")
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
    hung = None
    watch = HbWatch()
    try:
        while True:
            try:
                rc = proc.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                is_h, age, raw = watch.check()
                if is_h:
                    say(f"TAKILDI: {int(age)} sn heartbeat dosyası değişmedi (içerik: {(raw or '').strip()[:40]}), süreç öldürülüyor")
                    hung = kill_hung(proc, tail, age)
                    rc = -9
                    break
    except KeyboardInterrupt:
        try:
            rc = proc.wait(timeout=10)
        except Exception:
            proc.kill()
            rc = 130
    timer.cancel()
    t.join(timeout=2)
    out = hung if hung else list(tail)
    return rc, out, time.time() - started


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
    git("checkout", "-q", "-b", save)
    git("add", "-A")
    git("commit", "-q", "-m", f"çökme anı: {sig[:120]}")
    if branch and branch != "HEAD":
        git("checkout", "-q", branch)
    git("reset", "--hard", good)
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
        rc, tail, secs = run_once(args)
        text = "\n".join(tail)
        if rc == 0:
            mark_good()
            return 0
        crashed = "Traceback (most recent call last)" in text or (rc < 0 and rc not in (-2, -15))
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
        say(f"çöktü (rc={rc}, {secs:.0f}s) {sig[:90]}")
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
