# -*- coding: utf-8 -*-
"""Otopilot + ortak görev panosu — GİT = SUNUCU.

Termux ajanı, Claude oturumları, başka herhangi bir ajan AYNI panoyu (board/events.jsonl) okur/yazar.
Pano append-only olay günlüğüdür (add/claim/done/fail/release/cancel); durum olaylardan katlanarak
(fold) çıkar. .gitattributes `merge=union` sayesinde eşzamanlı eklemeler çakışmaz. Aynı göreve iki
sahip çıkarsa dosyadaki İLK geçerli claim kazanır; kaybeden bırakır. Sahiplik 45 dk sonra düşer.

Otopilot döngüsü (run_once): dal koruması → pull → görev sahiplen (yoksa boşlukları keşfet:
HANDOFF'taki yarım iş, kırık testler) → koş → HAKEM dosyası değişti mi? → test kapısı → yeşilse
commit+push + done, değilse geri al + fail (3 başarısızlıkta görev 'failed'). Evrim güvenlik
hattı (hakem dosyaları, test kapısı) aynen geçerli; burada gevşetilmez.

Kullanım (herkes için aynı):
  python -m agent.autopilot add "görev"      # direktif ver (insan veya ajan)
  python -m agent.autopilot list|status [--kisa]   # --kisa: en çok 8 satır özet
  python -m agent.autopilot claim|done <id> [not]|fail <id> [not]|release <id>|cancel <id>
  python -m agent.autopilot run              # tek tur
  python -m agent.autopilot loop [saniye]    # sürekli (durdur: `stop` veya state/STOP dosyası)
Kimlik: LOS_WHO (varsayılan termux-<host>). Claude oturumları: LOS_WHO=claude-<tarih>.
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import CONFIG

UTC = timezone.utc
BRANCH = "claude/continue"
CLAIM_TTL = timedelta(minutes=45)
MAX_TRIES = 3
MAX_PER_HOUR = 4          # kota/maliyet freni
MIN_INTERVAL = 60
GATE_TIMEOUT = 1500
DEDUPE_WINDOW = timedelta(hours=24)


def _root() -> Path:
    return Path(CONFIG.base_dir)


def _events_path() -> Path:
    return _root() / "board" / "events.jsonl"


def _stop_file() -> Path:
    return Path(CONFIG.state_dir) / "STOP"


def _last_seen_head_path() -> Path:
    return Path(CONFIG.state_dir) / "last_seen_head"


def _read_last_seen_head() -> str:
    try:
        return _last_seen_head_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _write_last_seen_head(h: str) -> None:
    p = _last_seen_head_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(h.strip() + "\n", encoding="utf-8")
        os.replace(str(tmp), str(p))
    except OSError:
        pass


def _now() -> datetime:
    return datetime.now(UTC)


def record_changes() -> list:
    """state/last_seen'deki hash'ten HEAD'e kadar commit'leri panoya 'change' olarak yaz.

    'board:' ile başlayan mesajlar (pano gürültüsü) atlanır. Son hash HEAD'e güncellenir.
    İlk çağrıda (last_seen boş) referans kurulur, geçmiş işlenmez. Dönüş: yazılan kayıtlar.
    """
    head = _head()
    if not head:
        return []
    last = _read_last_seen_head()
    if last and last != head:
        p = _git("log", "--format=%h|%an|%s", f"{last}..{head}", timeout=30)
        written = []
        if p.returncode == 0:
            for ln in (p.stdout or "").splitlines():
                parts = ln.split("|", 2)
                if len(parts) < 3:
                    continue
                h, an, subj = parts[0].strip(), parts[1].strip(), parts[2].strip()
                if subj.startswith("board:"):
                    continue
                written.append(append_event("change", hash=h, author=an, subject=subj))
        _write_last_seen_head(head)
        return written
    _write_last_seen_head(head)
    return []


def _iso(d: datetime) -> str:
    return d.isoformat(timespec="seconds")


def who_am_i() -> str:
    # PID dahil: aynı cihazda iki döngü aynı kimlikle aynı göreve "ikimiz de sahibiz" demesin
    return os.getenv("LOS_WHO") or f"termux-{socket.gethostname()}-{os.getpid()}"


def _git(*a, timeout=90):
    try:
        return subprocess.run(["git", *a], cwd=str(_root()), capture_output=True,
                              text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(a, 1, "", str(e))


# ── olay günlüğü ──────────────────────────────────────────────────────────
def read_events() -> list:
    try:
        lines = _events_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            d = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def append_event(ev: str, now: datetime = None, **kw) -> dict:
    rec = {"ts": _iso(now or _now()), "ev": ev, **kw}
    p = _events_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def fold(events: list) -> dict:
    """Olaylardan görev durumu: {id: {id,text,by,status,owner,claim_ts,tries,note,added}}.
    status: open | claimed | done | failed | cancelled. Sıra = dosya sırası (ilk geçerli claim kazanır)."""
    tasks = {}
    for e in events:
        ev, tid, who = e.get("ev"), e.get("id"), e.get("who", "")
        try:
            ts = datetime.fromisoformat(e["ts"])
        except Exception:
            continue
        if ev == "add":
            if tid and tid not in tasks:
                tasks[tid] = {"id": tid, "text": e.get("text", ""), "by": who, "status": "open",
                              "owner": "", "claim_ts": None, "tries": 0, "note": "", "added": ts}
            continue
        t = tasks.get(tid)
        if not t:
            continue
        if ev == "claim":
            expired = (t["status"] == "claimed" and t["claim_ts"] is not None
                       and ts - t["claim_ts"] > CLAIM_TTL)
            if t["status"] == "open" or expired:
                t.update(status="claimed", owner=who, claim_ts=ts)
        elif ev == "cancel" and t["status"] in ("open", "claimed"):
            t.update(status="cancelled", owner="")
        elif ev in ("done", "fail", "release") and t["status"] == "claimed" and t["owner"] == who:
            t["note"] = e.get("note", "")
            if ev == "done":
                t["status"] = "done"
            elif ev == "fail":
                t["tries"] += 1
                t.update(status="failed" if t["tries"] >= MAX_TRIES else "open", owner="")
            else:
                t.update(status="open", owner="")
    return tasks


# ── git senkronu ──────────────────────────────────────────────────────────
def pull() -> bool:
    p = _git("pull", "--rebase", "--autostash", "-q", "origin", BRANCH, timeout=120)
    if p.returncode != 0:
        _git("rebase", "--abort")
    return p.returncode == 0


def publish(msg: str) -> bool:
    """Pano değişikliğini commit'le ve BRANCH'e it (reddedilirse pull --rebase + tekrar)."""
    _git("add", "board")
    _git("commit", "-q", "-m", msg, "--", "board")      # değişiklik yoksa rc!=0: sorun değil
    for _ in range(4):
        if _git("push", "-q", "origin", f"HEAD:{BRANCH}", timeout=120).returncode == 0:
            return True
        pull()
    return False


def _dedupe_key(text: str) -> str:
    """Zaman damgalı yollar (reports/x-20261209...) yüzünden aynı bulgu farklı metin sayılmasın."""
    return re.sub(r"\d{8,}\S*", "#", (text or "").strip().lower())


def add_task(text: str, who: str = None, sync: bool = True) -> str:
    key = _dedupe_key(text)
    try:
        for t in fold(read_events()).values():   # aynı işin açık/sahipli kopyası varsa yenisini ekleme
            if t["status"] in ("open", "claimed") and _dedupe_key(t["text"]) == key:
                return t["id"]
    except Exception:  # noqa: BLE001 — pano okunamazsa eski davranış: ekle
        pass
    tid = uuid.uuid4().hex[:6]
    append_event("add", id=tid, who=who or who_am_i(), text=text.strip())
    if sync:
        publish(f"board: add {tid}")
    return tid


def finish(ev: str, tid: str, who: str = None, note: str = "", sync: bool = True) -> bool:
    append_event(ev, id=tid, who=who or who_am_i(), note=note[:300])
    return publish(f"board: {ev} {tid}") if sync else True


def _claimable(t: dict, now: datetime) -> bool:
    if t["status"] == "open":
        return True
    return bool(t["status"] == "claimed" and t["claim_ts"] and now - t["claim_ts"] > CLAIM_TTL)


def _wrong_venue(t: dict, who: str) -> bool:
    """'ajan:termux:' gorevleri yalniz telefonda anlamli (kamera/pano...): Actions'ta sahiplenilmez."""
    text = (t.get("text") or "").lstrip().lower()
    return text.startswith("ajan:termux:") and not (who or "").startswith("termux")


def _token_dead(out: str) -> bool:
    return "INVALID_TOKEN" in (out or "").upper()


def _tokdead_path() -> Path:
    return Path(CONFIG.state_dir) / "token_dead_until"


def _mark_tokdead(cooldown: int = 600):
    """Token geçersiz çıktı: cooldown sn boyunca LLM çağrısı YAPMA (gereksiz DeepSeek harcaması).
    state/ gitignore'lu — commit'lenmez."""
    try:
        p = _tokdead_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(int(time.time()) + max(1, cooldown)), encoding="utf-8")
    except Exception:
        pass


def _tokdead_active() -> bool:
    """Soğuma sürüyorsa True (doomed çağrı atlanır). Dosya yok/bozuksa False."""
    try:
        return time.time() < int(_tokdead_path().read_text(encoding="utf-8").strip())
    except Exception:
        return False


def claim_next(who: str = None, sync: bool = True):
    """İlk uygun görevi sahiplen. Başkası kazanırsa/yayınlanamazsa None (çifte iş yok)."""
    who = who or who_am_i()
    if sync:
        pull()
    now = _now()
    cand = next((t for t in fold(read_events()).values()
                 if _claimable(t, now) and not _wrong_venue(t, who)), None)
    if not cand:
        return None
    append_event("claim", id=cand["id"], who=who)
    if sync and not publish(f"board: claim {cand['id']} ({who})"):
        append_event("release", id=cand["id"], who=who, note="yayınlanamadı")
        return None
    t = fold(read_events()).get(cand["id"])
    return t if t and t["status"] == "claimed" and t["owner"] == who else None


# ── boşluk keşfi + test kapısı ────────────────────────────────────────────
def default_gate():
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-p", "no:debugging",
                            "-p", "no:debugging"],
                           cwd=str(_root()), capture_output=True, text=True, timeout=GATE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, "pytest zaman aşımı"
    tail = " | ".join((r.stdout or "").strip().splitlines()[-2:])
    return r.returncode == 0, tail


def failing_tests() -> set:
    """Tam test setini koş, kırık test kimlikleri kümesini ver (cihaza özgü kırıklar da görünür)."""
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:debugging",
                            "-rfE", "--tb=no"], cwd=str(_root()), capture_output=True,
                           text=True, timeout=GATE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return {"<pytest zaman aşımı>"}
    ids = {ln.split()[1] for ln in (r.stdout or "").splitlines()
           if ln.startswith(("FAILED ", "ERROR ")) and len(ln.split()) > 1}
    if r.returncode != 0 and not ids:
        ids = {f"<pytest rc={r.returncode}>"}
    return ids


def discover(gate=None, baseline=None) -> list:
    """Yapılacak iş yoksa: HANDOFF'ta yarım iş + kırık test → görev metni listesi.
    gate verilirse (ok,msg) kullanılır; yoksa baseline (kırık test kimlikleri) adlarıyla görev açar."""
    out = []
    try:
        from agent import handoff
        blk = handoff._get_block((_root() / "HANDOFF.md").read_text(encoding="utf-8"))
        if handoff._is_open(blk):
            line = next((ln for ln in blk.splitlines() if ln.strip().startswith("**Görev:**")), "")
            if line:
                out.append("HANDOFF'taki yarım işi tamamla: " + line.replace("**Görev:**", "").strip()[:200])
            else:
                # güncel biçim: açık [~] satırı (eski **Görev:** yoksa)
                tilde = next((ln for ln in blk.splitlines() if "[~]" in ln), "")
                if tilde:
                    out.append("HANDOFF'taki yarım işi tamamla: " + tilde.split("[~]", 1)[1].strip()[:200])
    except Exception:
        pass
    if gate is not None:
        ok, msg = gate()
        if not ok:
            out.append("Kırık testleri düzelt: " + msg[:200])
    elif baseline:
        out.append("Kırık testleri düzelt: " + ", ".join(sorted(baseline))[:200])
    try:                                           # ölü kod (öksüz) — #5a1e62
        from agent import codegraph as _cg
        orf = _cg.orphans(_cg.load_nodes(_root()))[:3]
        if orf:
            out.append("Ölü kod (öksüz) incele ve kaldır ya da bağla: " + ", ".join(orf)[:200])
    except Exception:
        pass
    return out


def _seen_recently(text: str, tasks: dict) -> bool:
    cut = _now() - DEDUPE_WINDOW
    return any(t["text"] == text and (t["status"] in ("open", "claimed") or t["added"] > cut)
               for t in tasks.values())


# ── tek tur ───────────────────────────────────────────────────────────────
def _head() -> str:
    return _git("rev-parse", "HEAD").stdout.strip()


def _revert(to: str = "HEAD"):
    """Çalışma ağacını ve (koşucu kendi commit attıysa) HEAD'i görev öncesine döndür."""
    _git("reset", "--hard", "-q", to)
    _git("clean", "-fdq")


REPORT_REL = "reports/son.md"


def kisa_ozet(max_lines: int = 8) -> str:
    """`status --kisa`: en çok 8 satır — sayılar, sahipli/açık görevler, son olay, son commit."""
    tasks = list(fold(read_events()).values())
    n = {k: sum(1 for t in tasks if t["status"] == k)
         for k in ("open", "claimed", "done", "failed", "cancelled")}
    lines = [f"pano: açık {n['open']} · sahipli {n['claimed']} · bitti {n['done']} · "
             f"başarısız {n['failed']} · iptal {n['cancelled']}"]
    for st, sym in (("claimed", "▶"), ("open", "○")):
        for t in [t for t in tasks if t["status"] == st][:2]:
            who = f" ({t['owner']})" if t["owner"] else ""
            lines.append(f"{sym} #{t['id']}{who} {t['text'][:55]}")
    ev = read_events()
    if ev:
        e = ev[-1]
        lines.append(f"son olay: {e.get('ev')} #{e.get('id', '-')} {e.get('who', '')} {str(e.get('ts', ''))[11:19]}")
    c = _git("log", "-1", "--format=%h %s").stdout.strip()
    if c:
        lines.append("son commit: " + c[:70])
    return "\n".join(lines[:max_lines])


def _changed_files(base: str) -> list:
    """base'den beri değişen dosyalar (koşucu commit'leri + çalışma ağacı + yeni dosyalar); pano/rapor hariç."""
    a = _git("diff", "--name-only", base).stdout.split()
    b = _git("ls-files", "-o", "--exclude-standard").stdout.split()
    return sorted({f for f in a + b if not f.startswith("board/") and f != REPORT_REL})


def _report(task: dict, who: str, result: str, t0: float, files: list, commit: bool):
    """reports/son.md (<=10 satır). Hiçbir hata otopiloti bozamaz. commit=True: yalnız bu dosyayı commit'ler."""
    try:
        fl = ", ".join(files[:6]) + (f" (+{len(files) - 6})" if len(files) > 6 else "")
        lines = ["# Otopilot son tur",
                 f"- görev: #{task['id']} {task['text'][:80]}",
                 f"- sonuç: {result[:140]}",
                 f"- süre: {time.time() - t0:.0f} sn",
                 f"- değişen: {fl or '-'}",
                 f"- ajan: {who} · {_iso(_now())}"]
        p = _root() / REPORT_REL
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if commit:
            _git("add", REPORT_REL)
            _git("commit", "-q", "-m", "autopilot: son tur raporu", "--", REPORT_REL)
    except Exception:
        pass


def _label_run(t0: float, label: str) -> None:
    """Koşunun (ts >= t0) state/traces.jsonl çağrılarına görev düzeyi 'good'/'bad' etiketi yaz.
    tools.distill'in mevcut etiket satırı biçimini kullanır; hata otopiloti ASLA bozmaz."""
    try:
        from tools import distill
        store = distill.get_store()
        if not store.enabled:
            return
        ids = []
        for r in distill._read(store.file):
            if r.get("kind") == "call" and r.get("task_id") and r.get("ts", 0) >= int(t0) \
                    and r["task_id"] not in ids:
                ids.append(r["task_id"])
        for tid in ids:
            store._append({"kind": "label", "task_id": tid, "label": label, "ts": int(time.time())})
    except Exception:
        pass


def run_once(runner=None, gate=None, who: str = None, sync: bool = True) -> dict:
    who = who or who_am_i()
    br = _git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if br != BRANCH:
        return {"action": "hata", "msg": f"dal {br!r}; `git checkout {BRANCH}` gerekli"}
    if _git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        return {"action": "atla", "msg": "yerel takipli değişiklik var (commit/stash et)"}
    if gate is None and _tokdead_active():
        # Son çağrı token'ı geçersiz dedi; soğuma bitene dek doomed LLM çağrısını ATLA (DeepSeek tasarrufu).
        # gate=None = gerçek otonom yol (CLI + idle_evolve); enjekte-gate testleri etkilenmez.
        return {"action": "atla", "msg": "DeepSeek token soğuması — doomed çağrı atlandı (token geçersizdi)"}
    injected = gate is not None
    memo = {}

    def baseline():
        if "b" not in memo:
            memo["b"] = failing_tests()          # görevden ÖNCEKİ kırıklar (yalnız bir kez ölçülür)
        return memo["b"]

    def regression_gate():
        yeni = failing_tests() - baseline()
        return (False, "yeni kırık: " + ", ".join(sorted(yeni))[:200]) if yeni else (True, "")

    if runner is None:
        from agent import cron
        runner = cron.default_runner

    task = claim_next(who, sync)
    if not task:
        tasks = fold(read_events())
        for text in (discover(gate) if injected else discover(baseline=baseline())):
            if not _seen_recently(text, tasks):
                add_task(text, who="otopilot", sync=sync)
        task = claim_next(who, sync)
    if not task:
        return {"action": "bos", "msg": "yapılacak iş yok"}

    if not injected:
        baseline()                               # runner'dan önce referans ölç
        gate = regression_gate
    head0 = _head()
    t0 = time.time()
    prompt = (f"[PANO #{task['id']}] {task['text']}\n"
              "Kurallar: CLAUDE.md'ye uy; hakem dosyalarına dokunma; testler yeşil kalmalı; "
              "bitince kısa özet ver, bitiremezsen nedenini yaz.")
    try:
        ok, out = runner(prompt)
    except Exception as e:
        ok, out = False, f"istisna: {e}"

    if not ok and _token_dead(out):
        # Token olmus: gorev 'fail' SAYILMAZ (suclu token, gorev degil) -> serbest birak, pano temiz kalsin
        _mark_tokdead()               # soguma: sonraki turlar doomed cagriyi atlasin
        _revert(head0)
        finish("release", task["id"], who, "DeepSeek token geçersiz — görev açık bırakıldı", sync)
        return {"action": "atla", "id": task["id"], "msg": "DeepSeek token geçersiz/süresi dolmuş"}

    reason = None
    if not ok:
        reason = "koşucu başarısız: " + (out or "")[-150:]
    else:
        from agent import acceptance
        touched = acceptance.judge_files_touched(_root())
        dirty = bool(_git("status", "--porcelain").stdout.strip())
        if touched:
            reason = "hakem dosyası değişti: " + ", ".join(touched)
        elif not dirty and _head() == head0 and not task["text"].lstrip().lower().startswith("[analiz]"):
            # Koşucu "başarılı" dönüp hiçbir şey yapmadıysa iş YAPILMAMIŞTIR (sessiz sahte başarı yok)
            reason = "değişiklik yok (koşucu çıktısı: " + (out or "").strip()[-150:].replace("\n", " ") + ")"
        else:
            g_ok, g_msg = gate()
            if not g_ok:
                reason = "test kapısı kırmızı: " + g_msg
    if reason:
        files = _changed_files(head0)
        _revert(head0)
        _label_run(t0, "bad")
        _report(task, who, "fail: " + reason, t0, files, commit=True)
        finish("fail", task["id"], who, reason, sync)
        try:
            record_changes()
        except Exception:
            pass
        return {"action": "fail", "id": task["id"], "msg": reason}

    _label_run(t0, "good")
    _report(task, who, "done: tamam", t0, _changed_files(head0), commit=False)   # ana commit'e girer
    _git("add", "-A")
    c = _git("commit", "-q", "-m", f"autopilot(#{task['id']}): {task['text'][:60]}")
    note = "tamam" if c.returncode == 0 else "tamam (değişiklik yok)"
    finish("done", task["id"], who, note, sync)
    try:
        record_changes()
    except Exception:
        pass
    return {"action": "done", "id": task["id"], "msg": note}


def _pid_file() -> Path:
    return Path(CONFIG.state_dir) / "autopilot.pid"


def _acquire_lock() -> bool:
    """Tek döngü kuralı: canlı başka otopilot varsa False."""
    pf = _pid_file()
    try:
        old = int(pf.read_text().strip())
        if old != os.getpid():
            os.kill(old, 0)                  # canlıysa istisna yok
            return False
    except (OSError, ValueError):
        pass                                  # dosya yok/bozuk/süreç ölü
    pf.parent.mkdir(parents=True, exist_ok=True)
    pf.write_text(str(os.getpid()))
    return True


def code_changed_since_head() -> bool:
    """agent/ veya config.py HEAD'e göre değişti mi? (evrim sonrası yeniden başlatma sinyali)."""
    p = _git("diff", "--name-only", "HEAD", "--", "agent", "config.py", timeout=30)
    return p.returncode == 0 and bool(p.stdout.strip())


def loop(interval: int = 600, **kw):
    interval = max(MIN_INTERVAL, int(interval))
    if not _acquire_lock():
        print("  ✗ başka bir otopilot zaten çalışıyor (state/autopilot.pid)", flush=True)
        return
    stamps = []
    while not _stop_file().exists():
        now = time.time()
        stamps = [s for s in stamps if now - s < 3600]
        if len(stamps) >= MAX_PER_HOUR:
            print("  ⏸  saatlik kota doldu, bekleniyor", flush=True)
        else:
            r = run_once(**kw)
            print(f"  ▶ otopilot: {r['action']} {r.get('id', '')} {r.get('msg', '')}", flush=True)
            if r["action"] in ("done", "fail"):
                stamps.append(now)
            try:
                record_changes()
            except Exception:
                pass
            if code_changed_since_head():
                print("  ↻ agent/ veya config.py değişti (HEAD'e göre); servis yeniden başlatsın diye çıkılıyor", flush=True)
                _pid_file().unlink(missing_ok=True)
                sys.exit(0)
        for _ in range(interval // 5):
            if _stop_file().exists():
                break
            time.sleep(5)
    _pid_file().unlink(missing_ok=True)
    print("  ■ otopilot durdu (state/STOP)", flush=True)


def _fmt(t: dict) -> str:
    own = f" ({t['owner']})" if t["owner"] else ""
    return f"[{t['status']:<9}] #{t['id']}{own} {t['text'][:90]}"


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else list(argv)
    cmd = a[0] if a else "status"
    if cmd == "add" and len(a) > 1:
        print("eklendi #" + add_task(" ".join(a[1:])))
    elif cmd in ("list", "status"):
        if cmd == "status":
            pull()
            if "--kisa" in a:
                print(kisa_ozet())
                return 0
        ts = [t for t in fold(read_events()).values() if cmd == "list" or t["status"] in ("open", "claimed")]
        print("\n".join(_fmt(t) for t in ts) or "pano boş")
    elif cmd == "claim":
        t = claim_next()
        print(_fmt(t) if t else "sahiplenilecek görev yok")
    elif cmd in ("done", "fail", "release", "cancel") and len(a) > 1:
        print("ok" if finish(cmd, a[1], note=" ".join(a[2:])) else "yerel yazıldı, push edilemedi")
    elif cmd == "run":
        print(json.dumps(run_once(), ensure_ascii=False))
    elif cmd == "loop":
        _stop_file().unlink(missing_ok=True)
        loop(int(a[1]) if len(a) > 1 else 600)
    elif cmd == "stop":
        _stop_file().parent.mkdir(parents=True, exist_ok=True)
        _stop_file().touch()
        print("durdurma bayrağı kondu")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
