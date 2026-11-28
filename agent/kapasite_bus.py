"""Kapasite veri yolu — oturumlar birbirinin yeteneklerini GitHub uzerinden kullanir.

Vizyon: her yuzey (Termux-LLM, Claude/sandbox, Actions) kendi `ortam.probe()`'unu
yayinlar (caps/<venue>.json); biri "su yetenegi su yerde calistir" ister
(bus/requests.jsonl); o yetenege sahip yuzeyin worker'i yapip sonucu geri yazar
(bus/results.jsonl). Boylece telefona hem LLM hem (gelecekte/Actions uzerinden)
baskasi git uzerinden erisir.

GUVENLIK (kullanici karari: allowlist + guard'li tam shell):
- kind="tool": YALNIZ telefon_* araclari (allowlist).
- kind="shell": executor.classify_risk ile; yalniz 'safe' calisir, 'confirm'/'block'
  gozetimsiz REDDEDILIR (telefonda onaylayacak kimse yok).
- Tum ciktilar livesync._redact ile taranir (sir degeri repoya sizmaz).
Guven siniri: private repoya push edebilen = kullanici. Kapat: LOS_BUS=0.
"""
import json
import time
import uuid
from pathlib import Path

from config import CONFIG

REQ = "bus/requests.jsonl"
RES = "bus/results.jsonl"
MAX_OUT = 4000


def _now():
    return time.strftime("%FT%TZ", time.gmtime())


def _root():
    return Path(CONFIG.base_dir)


def _append(rel, row):
    p = _root() / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _read(rel):
    try:
        return [json.loads(x) for x in (_root() / rel).read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        return []
    except Exception:  # noqa: BLE001
        return []


def _venue():
    try:
        from agent import ortam
        return ortam.venue()
    except Exception:  # noqa: BLE001
        return "?"


def _redact(s):
    try:
        from agent.livesync import _redact as r
        return r(s or "")
    except Exception:  # noqa: BLE001
        import re
        return re.sub(r"gh[pousr]_[A-Za-z0-9]{20,}", "***", s or "")


# ── yayinlama / farkindalik ─────────────────────────────────────────────
def publish(venue=None):
    """Bu yuzeyin ortam.probe()'unu caps/<venue>.json'a yaz (herkes gorsun)."""
    from agent import ortam
    p = ortam.probe()
    v = venue or p.get("venue", "?")
    d = _root() / "caps"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{v}.json"
    f.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    return f


def capabilities():
    """Tum yuzeylerin yetenekleri: {venue: probe}. 'kim neyi yapabiliyor'."""
    out = {}
    for f in (_root() / "caps").glob("*.json"):
        try:
            out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return out


# ── istek / sonuc ───────────────────────────────────────────────────────
def request(kind, payload, target="any", who=None, sync=True):
    """Bir yetenek istegi kuyruga koy. kind: 'tool'|'shell'. target: 'any'|venue."""
    rid = uuid.uuid4().hex[:8]
    _append(REQ, {"id": rid, "ts": _now(), "kind": kind, "payload": payload,
                  "target": target, "who": who or _venue(), "status": "open"})
    if sync:
        _sync(f"bus: istek {kind} {rid}")
    return rid


def results(limit=50):
    return _read(RES)[-limit:]


def _done_ids():
    return {r.get("id") for r in _read(RES)}


def pending(venue=None):
    """Bu yuzeyin isleyebilecegi, henuz sonuclanmamis istekler."""
    v = venue or _venue()
    done = _done_ids()
    out = []
    for r in _read(REQ):
        if r.get("id") in done:
            continue
        if r.get("target") not in ("any", v):
            continue
        out.append(r)
    return out


# ── calistirma (GUVENLIK burada) ─────────────────────────────────────────
def execute(r):
    """Tek istegi guvenli calistir -> sonuc sozlugu. Hic exception sizdirmaz."""
    kind, pl = r.get("kind"), r.get("payload")
    try:
        if kind == "tool":
            name = (pl or {}).get("name", "")
            args = (pl or {}).get("args", {}) or {}
            if not name.startswith("telefon_"):
                return _res(r, False, "yalnız telefon_* araçları (allowlist dışı)")
            from tools import telefon
            fn = getattr(telefon, name, None)
            if not callable(fn):
                return _res(r, False, f"bilinmeyen araç: {name}")
            return _res(r, True, str(fn(**args)))
        if kind == "shell":
            cmd = pl if isinstance(pl, str) else (pl or {}).get("cmd", "")
            from agent import executor
            risk = executor.classify_risk(cmd)
            if risk != "safe":
                return _res(r, False, f"reddedildi: guard '{risk}' — gözetimsiz çalıştırılmaz")
            res = executor.run(cmd, timeout=60)
            out = getattr(res, "output", "") or getattr(res, "stdout", "") or ""
            ok = getattr(res, "exit_code", getattr(res, "returncode", 1)) == 0
            return _res(r, ok, out)
        return _res(r, False, f"bilinmeyen kind: {kind}")
    except Exception as e:  # noqa: BLE001
        return _res(r, False, "hata: " + str(e)[:200])


def _res(r, ok, out):
    return {"id": r.get("id"), "ts": _now(), "venue": _venue(), "ok": bool(ok),
            "out": _redact(str(out))[:MAX_OUT], "kind": r.get("kind")}


def serve_once(sync=True):
    """Bu yuzeyin yetenegine uyan bekleyen istekleri isle; sonuclari yaz. Islenen sayisi doner."""
    publish(venue=_venue())
    n = 0
    for r in pending():
        res = execute(r)
        _append(RES, res)
        n += 1
    if n and sync:
        _sync(f"bus: {n} sonuç ({_venue()})")
    return n


def _sync(msg):
    """caps/ + bus/ degisikliklerini commit+push (livesync yardimcilari)."""
    try:
        from agent import livesync
        livesync._git("add", "caps", "bus", "live/cam")   # live/cam: kamera_yayinla görüntüleri
        livesync._git("commit", "-q", "-m", msg)
        return livesync._push()
    except Exception:  # noqa: BLE001
        return False


def start(is_busy=None, period=20, write=None):
    """webterm'den cagrilir: yetenegi yayinla + bekleyen istekleri periyodik isle. LOS_BUS=0 kapatir."""
    import os
    import threading
    w = write or (lambda s: None)
    if os.environ.get("LOS_BUS") == "0":
        w("🔌 kapasite veri yolu KAPALI (LOS_BUS=0)\n")
        return None

    def _loop():
        try:
            publish()
            _sync("bus: yetenek yayını " + _venue())
        except Exception:  # noqa: BLE001
            pass
        while True:
            time.sleep(period)
            try:
                if is_busy and is_busy():
                    continue
                n = serve_once(sync=True)
                if n:
                    w(f"🔌 veri yolu: {n} istek işlendi\n")
            except Exception:  # noqa: BLE001
                pass

    t = threading.Thread(target=_loop, name="kapasite-bus", daemon=True)
    t.start()
    w(f"🔌 kapasite veri yolu AÇIK (yer={_venue()}; guard'lı; kapat: LOS_BUS=0)\n")
    return t
