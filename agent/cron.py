# -*- coding: utf-8 -*-
"""Zamanlanmış görevler (Hermes 'cron scheduler' esinli) — cihazda daemon YOK.

Mimari kural gereği süreç sürekli çalışmaz: işler state/cron_jobs.json'da tutulur; GitHub Actions
(`cron-tick.yml`, 30 dk'da bir) `python -m agent.cron run` ile VADESİ GELENLERİ koşar.
Zaman dilimi UTC. Vade mantığı "yakalama" tipindedir: kaçırılan çok tekrar tek koşu sayılır.

Sözdizimi:  5 alanlı cron ("30 6 * * 1-5"; * , - / desteklenir, dow 0/7=Pazar) | "every 2h" (m/h/d) | "daily 08:30"
Güvenlik:   en az 15 dk aralık (LLM kotası), en çok 20 iş, görev metni gizli/enjeksiyon taramasından geçer,
            AJANIN kendi oluşturduğu iş (by=agent) KAPALI başlar; kullanıcı `enable` demeden koşmaz.
CLI:        python -m agent.cron add "<spec>" "<görev>" | list | remove ID | enable ID | disable ID | due | run
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import CONFIG

MAX_JOBS = 20
MIN_GAP = timedelta(minutes=15)
MAX_TASK = 500
RESULTS_KEEP = 100
RUN_TIMEOUT = 600
UTC = timezone.utc


@dataclass
class Schedule:
    kind: str                                   # "cron" | "every"
    interval: timedelta = timedelta(0)
    minutes: tuple = ()
    hours: tuple = ()
    doms: tuple = ()
    months: tuple = ()
    dows: tuple = ()
    dom_wild: bool = True
    dow_wild: bool = True

    def _day_ok(self, d) -> bool:
        if d.month not in self.months:
            return False
        dow = (d.weekday() + 1) % 7                    # python Pzt=0 -> cron Paz=0
        if self.dom_wild and self.dow_wild:
            return True
        if self.dom_wild:
            return dow in self.dows
        if self.dow_wild:
            return d.day in self.doms
        return d.day in self.doms or dow in self.dows   # Vixie: ikisi de kısıtlıysa VEYA

    def next_after(self, after: datetime) -> datetime:
        if self.kind == "every":
            return after + self.interval
        t = after.astimezone(UTC).replace(second=0, microsecond=0) + timedelta(minutes=1)
        d0 = t.date()
        for i in range(1500):                           # ~4 yıl (29 Şubat)
            d = d0 + timedelta(days=i)
            if not self._day_ok(d):
                continue
            for h in self.hours:
                if i == 0 and h < t.hour:
                    continue
                for m in self.minutes:
                    if i == 0 and h == t.hour and m < t.minute:
                        continue
                    return datetime(d.year, d.month, d.day, h, m, tzinfo=UTC)
        raise ValueError("zamanlama hiçbir tarihe denk gelmiyor")

    def min_gap(self, start: datetime) -> timedelta:
        if self.kind == "every":
            return self.interval
        gaps, t = [], self.next_after(start)
        for _ in range(200):
            try:
                n = self.next_after(t)
            except ValueError:                           # seyrek (örn. 29 Şubat): pencere dışı = çok büyük aralık
                break
            gaps.append(n - t)
            t = n
        return min(gaps) if gaps else timedelta(days=366 * 4)


def _field(tok: str, lo: int, hi: int, name: str):
    vals: set = set()
    for part in tok.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            if not s.isdigit() or int(s) < 1:
                raise ValueError(f"{name}: geçersiz adım '{s}'")
            step = int(s)
        if part == "*":
            a, b = lo, hi
        elif re.fullmatch(r"\d+-\d+", part):
            a, b = (int(x) for x in part.split("-"))
        elif part.isdigit():
            a = int(part)
            b = hi if step > 1 else a
        else:
            raise ValueError(f"{name}: geçersiz değer '{part}'")
        if not (lo <= a <= hi and lo <= b <= hi and a <= b):
            raise ValueError(f"{name}: {lo}-{hi} aralığı dışında '{part}'")
        vals.update(range(a, b + 1, step))
    return vals


def parse(spec: str) -> Schedule:
    s = (spec or "").strip()
    m = re.fullmatch(r"every\s+(\d+)\s*([mhd])", s, re.I)
    if m:
        n, u = int(m.group(1)), m.group(2).lower()
        iv = timedelta(minutes=n) if u == "m" else timedelta(hours=n) if u == "h" else timedelta(days=n)
        if n < 1:
            raise ValueError("aralık 1'den küçük olamaz")
        sch = Schedule("every", interval=iv)
    else:
        m = re.fullmatch(r"daily\s+(\d{1,2}):(\d{2})", s, re.I)
        if m:
            s = f"{int(m.group(2))} {int(m.group(1))} * * *"
        parts = s.split()
        if len(parts) != 5:
            raise ValueError("5 alanlı cron, 'every 2h' veya 'daily HH:MM' bekleniyor")
        mi = _field(parts[0], 0, 59, "dakika")
        ho = _field(parts[1], 0, 23, "saat")
        do = _field(parts[2], 1, 31, "ay günü")
        mo = _field(parts[3], 1, 12, "ay")
        dw = {0 if v == 7 else v for v in _field(parts[4], 0, 7, "hafta günü")}
        sch = Schedule("cron", minutes=tuple(sorted(mi)), hours=tuple(sorted(ho)), doms=tuple(sorted(do)),
                       months=tuple(sorted(mo)), dows=tuple(sorted(dw)),
                       dom_wild=parts[2] == "*", dow_wild=parts[4] == "*")
        sch.next_after(datetime.now(UTC))               # hiç denk gelmeyen zamanlamayı erken reddet
    if sch.min_gap(datetime.now(UTC)) < MIN_GAP:
        raise ValueError(f"en az {int(MIN_GAP.total_seconds() // 60)} dakika aralık gerekir (LLM kotası)")
    return sch


# ── depolama ───────────────────────────────────────────────────────────────
def _jobs_path() -> Path:
    return CONFIG.state_dir / "cron_jobs.json"


def _results_path() -> Path:
    return CONFIG.state_dir / "cron_results.jsonl"


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _from_iso(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def load_jobs() -> list[dict]:
    try:
        data = json.loads(_jobs_path().read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save_jobs(jobs: list[dict]) -> None:
    p = _jobs_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")


def add(spec: str, task: str, by: str = "user", now: datetime | None = None) -> tuple[bool, str]:
    from agent.curated_memory import validate_text
    task = (task or "").strip()
    err = validate_text(task)
    if err:
        return False, err
    if len(task) > MAX_TASK:
        return False, f"HATA: görev {MAX_TASK} karakteri aşıyor"
    try:
        parse(spec)
    except ValueError as e:
        return False, f"HATA: {e}"
    jobs = load_jobs()
    if len(jobs) >= MAX_JOBS:
        return False, f"HATA: en çok {MAX_JOBS} iş (önce birini sil)"
    job = {"id": uuid.uuid4().hex[:6], "spec": spec.strip(), "task": task, "by": by,
           "enabled": by != "agent", "created": _iso(now or datetime.now(UTC)), "last_run": None}
    jobs.append(job)
    _save_jobs(jobs)
    msg = f"Eklendi: {job['id']} ({job['spec']})"
    if not job["enabled"]:
        msg += " — KAPALI: kullanıcı onayı bekliyor (python -m agent.cron enable " + job["id"] + ")"
    return True, msg


def _set(job_id: str, **changes) -> tuple[bool, str]:
    jobs = load_jobs()
    for j in jobs:
        if j["id"] == job_id:
            j.update(changes)
            _save_jobs(jobs)
            return True, "tamam"
    return False, f"HATA: iş bulunamadı: {job_id}"


def remove(job_id: str) -> tuple[bool, str]:
    jobs = load_jobs()
    keep = [j for j in jobs if j["id"] != job_id]
    if len(keep) == len(jobs):
        return False, f"HATA: iş bulunamadı: {job_id}"
    _save_jobs(keep)
    return True, f"Silindi: {job_id}"


def set_enabled(job_id: str, enabled: bool) -> tuple[bool, str]:
    return _set(job_id, enabled=enabled)


def next_run(job: dict) -> datetime | None:
    try:
        base = _from_iso(job.get("last_run") or job["created"])
        return parse_cached(job["spec"]).next_after(base)
    except (ValueError, KeyError):
        return None


_CACHE: dict = {}


def parse_cached(spec: str) -> Schedule:
    if spec not in _CACHE:
        _CACHE[spec] = parse(spec)
    return _CACHE[spec]


def due(now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(UTC)
    out = []
    for j in load_jobs():
        if not j.get("enabled"):
            continue
        nr = next_run(j)
        if nr is not None and nr <= now:
            out.append(j)
    return out


def describe() -> str:
    jobs = load_jobs()
    if not jobs:
        return "(zamanlanmış iş yok)"
    lines = []
    for j in jobs:
        nr = next_run(j)
        lines.append(f"{j['id']} [{'açık' if j.get('enabled') else 'KAPALI'}] {j['spec']} → "
                     f"sonraki {_iso(nr) if nr else '?'} | {j['task'][:70]}")
    return "\n".join(lines)


# ── koşturma ───────────────────────────────────────────────────────────────
def _redact(text: str) -> str:
    from agent.curated_memory import SECRET_RX
    text = SECRET_RX.sub("***", text or "")
    try:
        tok = (CONFIG.state_dir / "token").read_text(encoding="utf-8").strip()
        if tok:
            text = text.replace(tok, "***")
    except OSError:
        pass
    return text


def default_runner(task: str) -> tuple[bool, str]:
    """Görevi başsız koş (batch workflow'uyla aynı giriş: stdin'e görev + /exit)."""
    try:
        r = subprocess.run([sys.executable, "-u", "losmanchos.py"], input=f"{task}\n/exit\n",
                           capture_output=True, text=True, timeout=RUN_TIMEOUT, cwd=str(CONFIG.base_dir),
                           env={**__import__("os").environ, "LOS_WORK_DIR": str(CONFIG.base_dir)})
    except subprocess.TimeoutExpired:
        return False, f"zaman aşımı ({RUN_TIMEOUT}s)"
    except OSError as e:
        return False, f"başlatılamadı: {e}"
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or ""))[-2000:]


def _append_result(rec: dict) -> None:
    p = _results_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        rows = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        rows = []
    rows.append(json.dumps(rec, ensure_ascii=False))
    p.write_text("\n".join(rows[-RESULTS_KEEP:]) + "\n", encoding="utf-8")


def run_due(runner=None, now: datetime | None = None, max_jobs: int = 3) -> list[dict]:
    """Vadesi gelenleri (en çok max_jobs) koş; sonucu cron_results.jsonl'a yaz; last_run'ı güncelle."""
    runner = runner or default_runner
    now = now or datetime.now(UTC)
    out = []
    for j in due(now)[:max_jobs]:
        try:
            ok, output = runner(j["task"])
        except Exception as e:                                   # tek iş patlarsa diğerleri koşsun
            ok, output = False, f"istisna: {e}"
        rec = {"id": j["id"], "ts": _iso(now), "ok": bool(ok), "task": j["task"][:120],
               "output": _redact(output)[-1500:]}
        _set(j["id"], last_run=_iso(now))                       # başarısız da ilerler (kota yakmasın)
        _append_result(rec)
        out.append(rec)
    return out


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else list(argv)
    cmd = a[0] if a else ""
    if cmd == "add" and len(a) == 3:
        ok, msg = add(a[1], a[2])
    elif cmd == "list":
        print(describe())
        return 0
    elif cmd == "remove" and len(a) == 2:
        ok, msg = remove(a[1])
    elif cmd in ("enable", "disable") and len(a) == 2:
        ok, msg = set_enabled(a[1], cmd == "enable")
    elif cmd == "due":
        d = due()
        print("\n".join(f"{j['id']} {j['spec']} | {j['task'][:70]}" for j in d) or "(vadesi gelen yok)")
        return 0
    elif cmd == "run":
        res = run_due()
        for r in res:
            print(f"{r['id']} {'OK' if r['ok'] else 'HATA'} | {r['task'][:60]}")
        print(f"{len(res)} iş koşuldu")
        return 0 if all(r["ok"] for r in res) else 1
    else:
        print(__doc__)
        return 2
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
