# -*- coding: utf-8 -*-
"""Beyin grafı: bütün repo = nöronlar (modüller), sinapslar (import), araçlar, LLM'e giden/gelen sinyaller.
Kullanım:
  python -m tools.beyin_graph [html=reports/beyin.html]        tek dosya, canlı JS (derleme yok)
  python -m tools.beyin_graph --serve [port=8099]              Termux'ta GERÇEK canlı (3 sn'de bir veri yeniler)
Sinyal kaynağı: state/traces.jsonl (yoksa origin/agent-work:lineage/traces.jsonl). YALNIZ boyut/süre/amaç alınır,
prompt/yanıt METNİ asla çıkmaz. Yeni sinaps: önceki reports/beyin.json ile karşılaştırılır (born damgası taşınır)."""
import ast
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LLM_FILES = ("agent.client", "agent.openai_client", "agent.local_client", "agent.claude_client")
ROOT_PY = ("config", "guard", "selfheal", "losmanchos")
KEEP_DAYS = 7
# mesaj hikâyesi adımı → hangi modül çalışmış sayılır (kullanım/boyut hesabı için)
STAGE_MOD = {"mesaj": "agent.loop", "niyet": "agent.intent", "yonlendirici": "agent.learned_router", "llm": "agent.client", "cevap": "agent.loop"}


def _now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def modules():
    out = {}
    for pat, reg in (("agent/*.py", "agent"), ("tools/*.py", "tools"), ("ui/*.py", "ui")):
        for p in sorted(ROOT.glob(pat)):
            if p.stem != "__init__":
                out[f"{reg}.{p.stem}"] = (reg, p)
    for n in ROOT_PY:
        if (ROOT / f"{n}.py").exists():
            out[n] = ("core", ROOT / f"{n}.py")
    return out


def imports_of(path, mod, known):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except SyntaxError:
        return set()
    pkg = mod.rsplit(".", 1)[0] if "." in mod else ""
    found = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            if n.level:
                base = ".".join(filter(None, [pkg, base]))
            names = [base] + [f"{base}.{a.name}" for a in n.names]
        else:
            continue
        for nm in names:
            if nm in known and nm != mod:
                found.add(nm)
    return found


_TOOLS_CACHE = {}


def tools_info():
    """LLM araçları. tools/*.py mtime imzası değişmedikçe önbellekten döner (--serve her 3 sn build() çağırır);
    yeni/değişen araç dosyası imzayı değiştirir -> registry yeniden okunur, grafta yeni elmas doğar."""
    try:
        sig = (str(ROOT),) + tuple((p.name, p.stat().st_mtime_ns) for p in sorted((ROOT / "tools").glob("*.py")))
    except OSError:
        sig = None
    if sig is not None and _TOOLS_CACHE.get("sig") == sig:
        return _TOOLS_CACHE["v"]
    try:
        sys.path.insert(0, str(ROOT))
        from tools.registry import ToolRegistry
        from agent.toolsets import TOOLSETS
        reg = ToolRegistry().list_tools(respect_toolsets=False)
    except Exception:  # noqa: BLE001
        return []
    ts = {}
    for sname, s in TOOLSETS.items():
        for t in s.get("tools", []):
            ts.setdefault(t, sname)
    out = [{"name": t["name"], "file": t.get("file", ""), "doc": (t.get("doc") or "")[:140],
            "set": ts.get(t["name"], "?")} for t in reg]
    if sig is not None:
        _TOOLS_CACHE.update(sig=sig, v=out)
    return out


def _git(*a):
    try:
        return subprocess.run(["git", *a], cwd=str(ROOT), capture_output=True, text=True, timeout=30).stdout
    except Exception:  # noqa: BLE001
        return ""


def _mod_of(path):
    """Dosya yolu -> beyin düğüm kimliği (agent/loop.py -> agent.loop); modül değilse None."""
    p = Path(path)
    if p.suffix != ".py":
        return None
    parts = p.with_suffix("").parts
    if len(parts) == 1 and parts[0] in ROOT_PY:
        return parts[0]
    if len(parts) == 2 and parts[0] in ("agent", "tools", "ui"):
        return ".".join(parts)
    return None


def _keep(f):
    return not (f.startswith(("state/", "__pycache__/")) or "/__pycache__/" in f or f.endswith(".pyc"))


def _numstat(lines):
    out = []
    for l in lines:
        a = l.split("\t")
        if len(a) == 3 and _keep(a[2]):
            out.append({"f": a[2], "m": _mod_of(a[2]), "add": int(a[0]) if a[0].isdigit() else 0,
                        "del": int(a[1]) if a[1].isdigit() else 0})
    return out


def _src_of(subject):
    """Commit kaynağı etiketi: live: = Termux ajanı (livesync), evrim: veya [oto-evrim] etiketli
    görev (idle_evolve.tick -> autopilot.add_task, "autopilot(#id): [oto-evrim] ..." olarak
    commit'lenir) = kendini geliştirme, kalan autopilot = otopilot, kalan = Claude/oturum."""
    s = (subject or "").lower()
    if s.startswith("pulse:"):
        return "claude"
    if s.startswith("live:"):
        return "ajan"
    if s.startswith(("evrim", "evolution")) or "[oto-evrim]" in s:
        return "evrim"
    if s.startswith(("autopilot", "ci(", "ci:")):
        return "otopilot"
    return "claude"


def _usage():
    """Düğüm kullanım sıklığı {id: sayı}: araç çağrıları (events) + son commit'lerde dokunulan modüller. Önem hesabı için."""
    out = {}
    try:
        from tools.beyin_events import read
        files = {t["name"]: "tools." + Path(t["file"]).stem for t in tools_info()}
        for e in read(400):
            if e.get("kind") == "tool" and e.get("name"):
                out["tool:" + e["name"]] = out.get("tool:" + e["name"], 0) + 1
                m = files.get(e["name"])
                if m:
                    out[m] = out.get(m, 0) + 1
            elif e.get("kind") == "stage":
                m = STAGE_MOD.get(e.get("step"))
                if m:
                    out[m] = out.get(m, 0) + 1
    except Exception:  # noqa: BLE001
        pass
    for f in _git("log", "-80", "--no-renames", "--name-only", "--format=").splitlines():
        m = _mod_of(f.strip()) if f.strip() else None
        if m:
            out[m] = out.get(m, 0) + 1
    return out


def _changes(n_commits=10, max_files=40):
    """Canlı değişiklik akışı: commit edilmemiş dosyalar (+/- satır) ve son commitler (+ HEAD'e henüz çekilmemiş origin commitleri).
    YALNIZ yol, satır sayısı ve commit başlığı çıkar; dosya içeriği ASLA."""
    dirty = _numstat(_git("diff", "--numstat", "--no-renames", "HEAD").splitlines())
    for f in _git("ls-files", "-o", "--exclude-standard").splitlines()[:max_files]:
        if _keep(f):
            try:
                n = len((ROOT / f).read_text(encoding="utf-8", errors="ignore").splitlines())
            except OSError:
                n = 0
            dirty.append({"f": f, "m": _mod_of(f), "add": n, "del": 0})
    br = _git("rev-parse", "--abbrev-ref", "HEAD").strip()
    refs, remote = ["HEAD"], set()
    if br and br != "HEAD" and _git("rev-parse", "--verify", "-q", "origin/" + br).strip():
        refs.append("origin/" + br)
        remote = set(_git("rev-list", "HEAD..origin/" + br).split())
    raw = _git("log", "-%d" % n_commits, "--no-renames", "--numstat", "--format=@%H|%h|%aI|%s", *refs)
    commits, cur = [], None
    for l in raw.splitlines():
        if l.startswith("@"):
            H, h, ts, sub = l[1:].split("|", 3)
            cur = None if sub.startswith("board:") else {"h": h, "ts": ts, "s": sub[:70], "r": H in remote, "src": _src_of(sub), "files": []}
            if cur:
                commits.append(cur)
        elif cur is not None and l.strip():
            cur["files"].extend(_numstat([l]))
    for c in commits:
        c["files"] = c["files"][:30]
    return {"dirty": dirty[:max_files], "commits": commits[:8]}


SHAPES = ("circle", "triangle", "square", "diamond", "hex", "star")
_CNAME = {"mavi": "#0a84ff", "blue": "#0a84ff", "kirmizi": "#ff453a", "kırmızı": "#ff453a", "red": "#ff453a",
          "yesil": "#30d158", "yeşil": "#30d158", "green": "#30d158", "sari": "#ffd60a", "sarı": "#ffd60a",
          "yellow": "#ffd60a", "turuncu": "#ff9f0a", "orange": "#ff9f0a", "mor": "#bf5af2", "purple": "#bf5af2",
          "pembe": "#ff6482", "pink": "#ff6482", "beyaz": "#ffffff", "white": "#ffffff", "siyah": "#222222",
          "black": "#222222", "gri": "#8e8e93", "gray": "#8e8e93", "turkuaz": "#40c8e0", "cyan": "#40c8e0"}
_SHN = {"ucgen": "triangle", "üçgen": "triangle", "kare": "square", "daire": "circle", "yuvarlak": "circle",
        "elmas": "diamond", "altigen": "hex", "altıgen": "hex", "yildiz": "star", "yıldız": "star"}
CUSTOM_BRANCH = "claude/continue"
_GIT_LOCK = __import__("threading").Lock()


def _say():
    """reports/claude_say.json: Claude'un (bu sohbetin dışından, git ile) sayfaya bıraktığı mesajlar -> son 5.
    Her kayıt: {id, ts(epoch sn), text, focus:[düğüm id]}. Sayfa yeni kaydı sohbette gösterir + focus düğümünü seçer (diğerleri kararır)."""
    try:
        d = json.loads((ROOT / "reports" / "claude_say.json").read_text(encoding="utf-8"))
        return [{"id": str(x.get("id")), "ts": x.get("ts"), "text": str(x.get("text", ""))[:600], "focus": [str(f) for f in (x.get("focus") or [])][:4]}
                for x in d.get("msgs", [])][-5:]
    except (OSError, ValueError, AttributeError):
        return []


def custom_path():
    return ROOT / "reports" / "beyin_custom.json"


def _custom_load():
    try:
        d = json.loads(custom_path().read_text(encoding="utf-8"))
        return [c for c in d.get("nodes", []) if isinstance(c, dict) and c.get("name")]
    except (OSError, ValueError, AttributeError):
        return []


def _color(c, default="#0a84ff"):
    import re
    c = str(c or "").strip().lower()
    if c in _CNAME:
        return _CNAME[c]
    return c if re.fullmatch(r"#[0-9a-f]{3}|#[0-9a-f]{6}", c) else default


def _git_commit(path, msg):
    """YALNIZ bu dosyayı commit'ler (başka kirli dosyaları süpürmez). Yalnız CUSTOM_BRANCH'te; sonra best-effort push.
    LOS_BEYIN_GIT=0 kapatır, LOS_BEYIN_PUSH=0 yalnız push'u kapatır. -> {committed, commit, pushed, note}"""
    import os
    r = {"committed": False, "commit": "", "pushed": False, "note": ""}
    if os.environ.get("LOS_BEYIN_GIT", "1") == "0":
        r["note"] = "git kapalı"
        return r
    with _GIT_LOCK:
        br = _git("rev-parse", "--abbrev-ref", "HEAD").strip()
        if br != CUSTOM_BRANCH:
            r["note"] = "dal %s (yalnız %s'e commit atılır): dosya yazıldı, commit YOK" % (br or "?", CUSTOM_BRANCH)
            return r
        rel = str(Path(path).relative_to(ROOT))
        _git("add", "--", rel)
        ident = [] if _git("config", "user.email").strip() else ["-c", "user.name=los03", "-c", "user.email=34426628+los03@users.noreply.github.com"]
        cp = subprocess.run(["git", *ident, "commit", "-q", "-m", msg, "--", rel], cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        if cp.returncode != 0:
            r["note"] = ("değişiklik yok" if "nothing" in (cp.stdout + cp.stderr) else (cp.stderr or cp.stdout)[:120])
            return r
        r.update(committed=True, commit=_git("rev-parse", "--short", "HEAD").strip())
        if os.environ.get("LOS_BEYIN_PUSH", "1") == "0":
            r["note"] = "push kapalı"
            return r
        for attempt in (0, 1):
            try:
                pp = subprocess.run(["git", "push", "-q", "origin", "HEAD:" + CUSTOM_BRANCH], cwd=str(ROOT), capture_output=True, text=True, timeout=40)
            except Exception:  # noqa: BLE001
                break
            if pp.returncode == 0:
                r["pushed"] = True
                return r
            if attempt == 0:
                subprocess.run(["git", "pull", "--rebase", "--autostash", "-q", "origin", CUSTOM_BRANCH], cwd=str(ROOT), capture_output=True, text=True, timeout=60)
        r["note"] = "push edilemedi (commit yerelde; sonra senkronla)"
        return r


def _custom_write(nodes, msg):
    custom_path().parent.mkdir(parents=True, exist_ok=True)
    custom_path().write_text(json.dumps({"nodes": nodes}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return _git_commit(custom_path(), msg)


def custom_set(spec):
    """Özel nokta ekle/güncelle (aynı isim = yalnız VERİLEN alanlar değişir). reports/beyin_custom.json + git commit.
    spec: name, color, shape, glow, anim(blink|rainbow), colors[], links[], note. Hata -> ValueError."""
    if not isinstance(spec, dict):
        raise ValueError("geçersiz komut")
    name = str(spec.get("name") or "").strip()[:30]
    if not name or any(ch in name for ch in "\n\r\t"):
        raise ValueError("nokta adı boş/geçersiz")
    nodes = _custom_load()
    cur = next((c for c in nodes if c["name"] == name), None)
    new = dict(cur or {"name": name})
    if "color" in spec:
        new["color"] = _color(spec["color"])
    if "shape" in spec:
        sh = str(spec["shape"] or "").strip().lower()
        new["shape"] = _SHN.get(sh) or (sh if sh in SHAPES else "circle")
    if "glow" in spec:
        new["glow"] = bool(spec["glow"])
    if "anim" in spec or "animation" in spec:
        a = str(spec.get("anim", spec.get("animation")) or "").lower()
        new["anim"] = a if a in ("blink", "rainbow") else ""
    if "colors" in spec:
        cs = spec["colors"] if isinstance(spec["colors"], list) else []
        new["colors"] = [_color(c) for c in cs[:6]]
    if "links" in spec or "connect_to" in spec:
        ls = spec.get("links", spec.get("connect_to"))
        new["links"] = [str(x)[:80] for x in (ls if isinstance(ls, list) else [])][:12]
    if "note" in spec:
        new["note"] = str(spec["note"] or "")[:120]
    new.setdefault("color", "#0a84ff")
    nodes = [new if c["name"] == name else c for c in nodes] if cur else nodes + [new]
    git = _custom_write(nodes, "beyin: nokta %s %s" % ("güncellendi" if cur else "eklendi", name))
    return dict(git, name=name, updated=bool(cur), node=new)


def custom_remove(name):
    """Özel noktayı sil (yalnız sonradan eklenenler; repo modülleri silinemez). git commit."""
    name = str(name or "").strip().replace("nokta:", "", 1)
    nodes = _custom_load()
    if not any(c["name"] == name for c in nodes):
        raise ValueError("böyle bir özel nokta yok: %s" % name)
    git = _custom_write([c for c in nodes if c["name"] != name], "beyin: nokta silindi %s" % name)
    return dict(git, name=name, removed=True)


def _git_txt(g):
    if g.get("committed"):
        return "commit %s%s" % (g["commit"], " · push ok" if g.get("pushed") else " · " + (g.get("note") or "push yok"))
    return "commit yok: " + (g.get("note") or "?")


def _apply_directives(text):
    """Yanıt sonundaki '@@BEYIN {json}' / '@@GOREV metin' satırlarını çalıştırır -> (temiz_metin, [{kind,ok,text}]).
    LLM 'yapamam' demek yerine bu iki yoldan iş yapar: nokta düzenleme (git commit) veya ajana kod görevi (pano, git)."""
    import re
    acts, keep = [], []
    for line in str(text or "").splitlines():
        m = re.match(r"^\s*@@(BEYIN|GOREV)\s+(.+?)\s*$", line)
        if not m or len(acts) >= 5:
            keep.append(line)
            continue
        kind, arg = m.groups()
        try:
            if kind == "GOREV":
                acts.append({"kind": "gorev", "ok": True, "text": "📌 görev #%s ajana verildi (pano → git)" % add_task(arg[:500])})
            else:
                spec = json.loads(arg)
                if str(spec.get("op", "set")) == "remove":
                    g = custom_remove(spec.get("name"))
                    acts.append({"kind": "nokta", "ok": True, "text": "🗑 %s silindi · %s" % (g["name"], _git_txt(g))})
                else:
                    g = custom_set(spec)
                    acts.append({"kind": "nokta", "ok": True, "text": "%s %s · %s" % ("🎨" if g["updated"] else "➕", g["name"], _git_txt(g))})
        except Exception as e:  # noqa: BLE001
            acts.append({"kind": kind.lower(), "ok": False, "text": "✗ %s: %s" % (kind, str(e)[:120])})
    return "\n".join(keep).strip(), acts


def read_traces(limit=40):
    p = ROOT / "state" / "traces.jsonl"
    txt = p.read_text(encoding="utf-8", errors="ignore") if p.exists() else _git("show", "origin/agent-work:lineage/traces.jsonl")
    calls = []
    for l in txt.splitlines()[-4000:]:
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("kind") == "call":
            calls.append({"ts": d.get("ts"), "purpose": str(d.get("purpose") or "")[:40], "model": str(d.get("model") or "")[:30],
                          "in": len(str(d.get("system") or "")) + len(str(d.get("prompt") or "")),
                          "out": len(str(d.get("response") or "")), "secs": d.get("secs"), "ok": bool(d.get("ok", True))})
    return calls[-limit:]


def read_board(limit=30):
    p = ROOT / "board" / "events.jsonl"
    if not p.exists():
        return []
    ev = []
    for l in p.read_text(encoding="utf-8").splitlines()[-limit:]:
        try:
            e = json.loads(l)
            ev.append({"ts": e.get("ts"), "ev": e.get("ev"), "id": e.get("id"), "who": str(e.get("who", ""))[:24]})
        except ValueError:
            pass
    return ev


def _agent_of(w):
    w = str(w)
    return "actions" if w.startswith("actions") else ("claude" if w.startswith("claude") else "termux")


def _gate_stats(steps):
    """Evrim turlarını kapı sonucuna göre say (#145dd2): geçti/kaldı/atlandı + kaldıysa NEDEN
    (hakem dosyası / test kapısı / değişiklik yok / koşucu). msg metninden sınıflandırır."""
    c = {"gecti": 0, "kaldi": 0, "atlandi": 0, "hakem": 0, "test": 0, "degisiklik_yok": 0, "kosucu": 0}
    for s in steps or []:
        a = s.get("action")
        if a == "done":
            c["gecti"] += 1
        elif a == "fail":
            c["kaldi"] += 1
            m = (s.get("msg") or "").lower()
            if "hakem" in m:
                c["hakem"] += 1
            elif "test kapısı" in m or "test kapisi" in m or "yeni kırık" in m or "yeni kirik" in m:
                c["test"] += 1
            elif "değişiklik yok" in m or "degisiklik yok" in m:
                c["degisiklik_yok"] += 1
            else:
                c["kosucu"] += 1
        else:                      # atla / bos / bilinmeyen
            c["atlandi"] += 1
    return c


def _yetenek():
    """Yetenek benchmark trendi (state/eval.jsonl, eval.yml Actions'ta koşar) -> sayfadaki
    '🎯 yetenek' çipi. 'Ajan gerçekten daha mı iyi?' (sia/OpenTracy gibi benchmark görünürlüğü)."""
    try:
        from agent import evalset
        return evalset.summary()
    except Exception:  # noqa: BLE001
        return {"var": False}


def _evrim(limit=40):
    """Boşta oto-evrim günlüğü (state/evrim.jsonl) -> {gen, steps, stats}. Sayfada 'nesil' paneli izler."""
    try:
        from agent import idle_evolve as IE
        steps = IE.ledger(limit)
        return {"gen": IE.generation(), "steps": steps, "stats": _gate_stats(steps)}
    except Exception:  # noqa: BLE001
        return {"gen": 0, "steps": [], "stats": _gate_stats([])}


def _ortam():
    """Canlı ortam/yetenek sondası (agent.ortam) -> sayfada 'nerede/ne yapabiliyorum'. Sır DEĞERİ yok."""
    try:
        from agent import ortam
        return ortam.probe()
    except Exception:  # noqa: BLE001
        return {"venue": "?"}


def _cam(limit=12):
    """live/cam/ kamera fotoğrafları (yeniden eskiye): sayfadaki sürüklenebilir kare için."""
    try:
        fs = sorted((p.name for p in (ROOT / "live" / "cam").glob("los_*.jpg")), reverse=True)[:limit]
        return {"latest": fs[0] if fs else "", "list": fs}
    except Exception:  # noqa: BLE001
        return {"latest": "", "list": []}


def _kapasite():
    """Yetenek örgüsü: tüm yüzeylerin yetenekleri + son veri yolu sonuçları (başka oturumları gör)."""
    try:
        from agent import kapasite_bus as K
        caps = {v: {"venue": p.get("venue"), "termux": sorted((p.get("termux") or {})),
                    "aygitlar": sorted((p.get("aygitlar") or {})), "ag": (p.get("ag") or {}).get("beklenen_erisim")}
                for v, p in K.capabilities().items()}
        return {"venues": caps, "bus": K.results(10)}
    except Exception:  # noqa: BLE001
        return {"venues": {}, "bus": []}


def _agents(max_age_min=45):
    """Panodan {ajan: {id, text, ts}} = ajanın ŞU AN sahiplendiği görev (kim ne yapıyor). Metin <=60 kr; 45 dk'dan eski claim düşer."""
    p = ROOT / "board" / "events.jsonl"
    if not p.exists():
        return {}
    T, last = {}, {}
    for l in p.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(l)
        except ValueError:
            continue
        i, k = e.get("id"), e.get("ev")
        t = T.setdefault(i, {"st": "open"})
        if k == "add":
            t["text"] = str(e.get("text", ""))[:60]
        elif k == "claim":
            t["st"] = "claimed"
            last[_agent_of(e.get("who", ""))] = {"id": i, "ts": e.get("ts")}
        elif k in ("done", "fail", "release", "cancel"):
            t["st"] = "closed"
    out, now = {}, dt.datetime.now(dt.timezone.utc)
    for a, c in last.items():
        t = T.get(c["id"], {})
        try:
            age = (now - dt.datetime.fromisoformat(str(c["ts"]))).total_seconds() / 60
        except (ValueError, TypeError):
            age = 0
        if t.get("st") == "claimed" and age <= max_age_min:
            out[a] = {"id": c["id"], "text": t.get("text", ""), "ts": c["ts"]}
    return out


_USER_TS = {"t": 0.0}
_SRC_AGENT = {"claude": "claude", "ajan": "termux", "evrim": "termux", "otopilot": "actions"}


def _touch_user():
    _USER_TS["t"] = __import__("time").time()


def _age_min(ts, now):
    try:
        return max(0.0, (now - dt.datetime.fromisoformat(str(ts))).total_seconds() / 60)
    except (ValueError, TypeError):
        return None


def _activity(agents, changes, signals, now=None, window=12):
    """Düğüm aktifliği {id: {on, text, age}}: ajanlar (claim YA DA son commit/pulse <= window dk), KULLANICI (son /ask|/task), LLM (son çağrı).
    'pulse: ...' commit'i = Claude'un o an ne yaptığı (tools.claude_pulse). Sadece başlık/zaman, içerik YOK."""
    now = now or dt.datetime.now(dt.timezone.utc)
    out = {}
    for c in (changes or {}).get("commits", []):  # yeniden eskiye
        a = _SRC_AGENT.get(c.get("src"))
        age = _age_min(c.get("ts"), now)
        if not a or a in out or age is None:
            continue
        txt = c.get("s", "")
        if txt.lower().startswith("pulse:"):
            txt = txt[6:].strip()
        out[a] = {"on": age <= window, "text": txt[:44], "age": round(age, 1)}
    for a, c in (agents or {}).items():
        out[a] = {"on": True, "text": ("#%s %s" % (c["id"], c.get("text", "")))[:44], "age": 0}
    t = _USER_TS["t"]
    if t:
        age = (__import__("time").time() - t) / 60
        out["KULLANICI"] = {"on": age <= 5, "text": "son istek", "age": round(age, 1)}
    sig = (signals or [])[-1:] or [None]
    if sig[0]:
        age = (now.timestamp() - float(sig[0].get("ts") or 0)) / 60
        ok = sig[0].get("ok", True)
        out["LLM"] = {"on": age <= 2, "text": ("çağrı tamam" if ok else "çağrı BAŞARISIZ (token?)"), "age": round(age, 1), "ok": bool(ok)}
    return out


def _events():
    try:
        from tools.beyin_events import read
        return read()
    except Exception:  # noqa: BLE001
        return []


# --- AJAN KATKI RENGİ: her modülü, git geçmişinde en çok kim değiştirdiyse o ajanın
# rengiyle boya (ortak değişen modül -> katkı oranına göre KARIŞIK renk). 3 ajan:
#   ben (kullanıcı/los03) · sen (Claude, bulut sohbet) · termux (cihazdaki otonom ajan + otomasyon).
# Mevcut kimlik renkleriyle tutarlı (FIX: KULLANICI=pembe, claude=sarı, termux=turuncu).
AG_COL = {"user": "#ff6482", "claude": "#ffd60a", "termux": "#ff9f0a"}
_CONTRIB_CACHE = {}


def _agent_cls(email, name):
    """Commit yazarını 3 ajandan birine eşle."""
    e = (email or "").lower()
    n = (name or "").lower()
    if "los03" in e or "los03" in n or "34426628" in e:
        return "user"
    if e.endswith("@anthropic.com"):
        return "claude"
    return "termux"   # claude@local, bot 'claude', ci, github-actions, bilinmeyen = cihaz/ajan


def _hexblend(mix):
    """Katkı oranlarına göre ağırlıklı RGB karışımı -> #rrggbb."""
    tot = sum(mix.values()) or 1.0
    r = g = b = 0.0
    for k, f in mix.items():
        c = AG_COL[k].lstrip("#")
        r += int(c[0:2], 16) * f
        g += int(c[2:4], 16) * f
        b += int(c[4:6], 16) * f
    return "#%02x%02x%02x" % (int(r / tot), int(g / tot), int(b / tot))


_MEGA = 150  # bu kadar çok dosyaya dokunan commit = squash/geçmiş sıkıştırma; atıf sinyali değil, atlanır (gerçek büyük feature commit'leri ~100 dosya sayılır)


def _contrib(mods):
    """modül id -> {agent(baskın), agc(karışık renk hex), amix(oranlar)}. Git yoksa {}.
    Satır değil COMMIT sayar (geçmiş tek commit'e sıkışmış olabilir); dev squash commit'leri atlar;
    Claude'un Co-Authored-By trailer'ını yazar alanından üstün tutar."""
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT),
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return {}
    if head and head in _CONTRIB_CACHE:
        return _CONTRIB_CACHE[head]
    path2mod = {}
    for m, (reg, p) in mods.items():
        try:
            path2mod[str(p.relative_to(ROOT))] = m
        except ValueError:
            pass
    tally = {}
    try:
        # tek geçiş: her commit için başlık satırı (sha, email, ad, co-author trailer) + dokunulan dosyalar (--name-only)
        r = subprocess.run(["git", "log", "--no-merges", "--name-only",
                            "--format=%x01%ae%x09%an%x09%(trailers:key=Co-authored-by,valueonly)"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=90)
        cur, files = "termux", []

        def flush():
            if not files:
                return
            # SQUASH/TOPLU REFACTOR (çok dosya) atıf sinyali DEĞİL -> TAMAMEN ATLA.
            # (Eskiden 3 ajana eşit yazılıyordu ama bu her modülü ~%33'e çekip anlamsızlaştırıyordu.)
            # Böylece yüzdeler gerçek, hedefli commit'lerden gelir; yalnız squash'ta geçen dosya renksiz kalır.
            if len(files) > _MEGA:
                return
            for pth in files:
                m = path2mod.get(pth)
                if not m:
                    continue
                t = tally.setdefault(m, {})
                t[cur] = t.get(cur, 0) + 1

        for line in r.stdout.split("\n"):
            if line.startswith("\x01"):
                flush()
                files = []
                f = line[1:].split("\t")
                email, name, tr = (f + ["", "", ""])[:3]
                cur = "claude" if "claude" in tr.lower() else _agent_cls(email, name)
            elif line.strip():
                files.append(line.strip())
        flush()
    except Exception:
        return {}
    out = {}
    for m, d in tally.items():
        tot = sum(d.values()) or 1
        mix = {k: d.get(k, 0) / tot for k in AG_COL}
        out[m] = {"agent": max(d, key=d.get), "agc": _hexblend(mix),
                  "amix": {k: round(v, 2) for k, v in mix.items()}}
    if head:
        _CONTRIB_CACHE.clear()
        _CONTRIB_CACHE[head] = out
    return out


def build(prev_path=None):
    mods = modules()
    contrib = _contrib(mods)
    known = set(mods)
    prev = {}
    pp = Path(prev_path) if prev_path else ROOT / "reports" / "beyin.json"
    if pp.exists():
        try:
            prev = json.loads(pp.read_text(encoding="utf-8"))
        except ValueError:
            prev = {}
    pn = {n["id"]: n for n in prev.get("nodes", [])}
    pe = {f'{e["s"]}>{e["t"]}': e for e in prev.get("edges", [])}
    now = _now()
    first = not prev
    nodes, edges = [], []
    for m, (reg, p) in mods.items():
        lines = len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
        nd = {"id": m, "kind": "mod", "reg": reg, "lines": lines}
        c = contrib.get(m)
        if c:
            nd.update(c)   # agent (baskın), agc (karışık renk), amix (oranlar)
        nodes.append(nd)
        for t in sorted(imports_of(p, m, known)):
            edges.append({"s": m, "t": t, "k": "imp"})
    for t in tools_info():
        tid = "tool:" + t["name"]
        nodes.append({"id": tid, "kind": "tool", "reg": "arac", "set": t["set"], "doc": t["doc"], "lines": 3})
        mod = "tools." + Path(t["file"]).stem
        edges.append({"s": "tools.registry", "t": tid, "k": "tool"})
        if mod in known:
            edges.append({"s": tid, "t": mod, "k": "def"})
    for sp, reg in (("ext:LLM", "dis"), ("ext:KULLANICI", "dis"), ("ext:GIT", "dis")):
        nodes.append({"id": sp, "kind": "ext", "reg": reg, "lines": 40})
    for m in LLM_FILES:
        if m in known:
            edges.append({"s": m, "t": "ext:LLM", "k": "llm"})
    if "agent.loop" in known:
        edges.append({"s": "ext:KULLANICI", "t": "losmanchos" if "losmanchos" in known else "agent.loop", "k": "usr"})
    agents = _agents()
    for a in ("actions", "termux", "claude"):
        doc = ("şu an: #%s %s" % (agents[a]["id"], agents[a]["text"])) if a in agents else "boşta"
        nodes.append({"id": "ajan:" + a, "kind": "ext", "reg": "dis", "lines": 25, "doc": doc})
        if "agent.autopilot" in known:
            edges.append({"s": "ajan:" + a, "t": "agent.autopilot", "k": "usr"})
    ids = {n["id"] for n in nodes} | {"nokta:" + c["name"] for c in _custom_load()}
    for c in _custom_load():
        nid = "nokta:" + c["name"]
        sh = c.get("shape") if c.get("shape") in SHAPES else "circle"
        nodes.append({"id": nid, "kind": "mod", "reg": "ozel", "lines": 40, "custom": True, "color": _color(c.get("color")),
                      "shape": sh, "glow": bool(c.get("glow")), "anim": c.get("anim") or "",
                      "colors": [_color(x) for x in (c.get("colors") or [])][:6] or None, "doc": str(c.get("note") or "Eklenmiş nokta")})
        for t in c.get("links") or []:
            if t in ids and t != nid:
                edges.append({"s": nid, "t": t, "k": "note"})
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for n in nodes:
        old = pn.get(n["id"])
        b = (old or {}).get("born") or (None if (first or old) else now)
        if b and b >= cutoff:
            n["born"] = b
    for e in edges:
        old = pe.get(f'{e["s"]}>{e["t"]}')
        b = (old or {}).get("born") or (None if (first or old) else now)
        if b and b >= cutoff:
            e["born"] = b
    _ch, _sig = _changes(), read_traces()
    return {"generated": now, "nodes": nodes, "edges": edges, "signals": _sig, "events": _events(), "board": read_board(), "agents": agents, "changes": _ch, "activity": _activity(agents, _ch, _sig), "usage": _usage(), "say": _say(), "evrim": _evrim(), "yetenek": _yetenek(), "ortam": _ortam(), "kapasite": _kapasite(), "cam": _cam(),
            "stats": {"nodes": len(nodes), "edges": len(edges), "tools": sum(n["kind"] == "tool" for n in nodes),
                      "born_nodes": sum("born" in n for n in nodes), "born_edges": sum("born" in e for e in edges)}}


_STAGE_RE = re.compile(r'_stage\("(\w+)"')
_DEF_RE = re.compile(r"^\s*(?:async\s+)?def (\w+)\(")


def _win(lines, i, rel, before=5, after=9):
    a, b = max(0, i - before), min(len(lines), i + after)
    return {"f": rel, "a": a + 1, "h": i + 1, "t": "\n".join(l.rstrip()[:110] for l in lines[a:b])}


_TOP_RE = re.compile(r"^(?:async\s+def|def|class)\s+\w+")


def _node_code(node_ids, cap=120_000):
    """Kendi kodu olmayan her modul noronu icin gercek kaynaktan kisa parca (ilk sinif/fonksiyon). Yalniz okur."""
    out, size = {}, 0
    for nid in node_ids:
        nid = str(nid)
        if nid.startswith(("tool:", "ext:", "nokta:", "ajan:")) or not re.fullmatch(r"[\w.]+", nid):
            continue
        rel = nid.replace(".", "/") + ".py"
        try:
            ls = (ROOT / rel).read_text(encoding="utf-8").split("\n")
        except (OSError, UnicodeDecodeError):
            continue
        i = next((k for k, l in enumerate(ls) if _TOP_RE.match(l)), 0)
        w = _win(ls, i, rel, 0, 10)
        size += len(w["t"])
        if size > cap:
            break
        out["node:" + nid] = w
    return out


def _edge_code(edges, hub="agent.loop", cap=90_000):
    """Ara halka: a modulunde b'ye atif yapan ILGILI fonksiyon (def satiri + atif satiri). CODE['edge:a|b'] (iki yon). hub'dan BFS agaci kenarlari once."""
    adj, pairs = {}, []
    for e in edges or []:
        a, b = str(e.get("s")), str(e.get("t"))
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
        pairs.append((a, b))
    first, seen, q = [], {hub}, [hub]
    while q:
        x = q.pop(0)
        for y in adj.get(x, []):
            if y not in seen:
                seen.add(y)
                first.append((x, y))
                q.append(y)
    order, done = first + pairs, set()
    cache, out, size = {}, {}, 0

    def lines_of(nid):
        if nid not in cache:
            cache[nid] = None
            if re.fullmatch(r"[\w.]+", nid) and not nid.startswith(("tool:", "ext:")):
                try:
                    cache[nid] = (nid.replace(".", "/") + ".py", (ROOT / (nid.replace(".", "/") + ".py")).read_text(encoding="utf-8").split("\n"))
                except (OSError, UnicodeDecodeError):
                    pass
        return cache[nid]

    def find(a, b):
        fl = lines_of(a)
        if not fl:
            return None
        name = re.escape(b.split(".")[-1].replace("tool:", ""))
        ls = fl[1]
        hit = next((i for i, l in enumerate(ls) if re.search(r"^\s*(?:from|import)\b.*\b" + name + r"\b", l)), None)
        if hit is None:
            hit = next((i for i, l in enumerate(ls) if re.search(r"\b" + name + r"\b", l) and not l.lstrip().startswith("#")), None)
        if hit is None:
            return None
        ind = len(ls[hit]) - len(ls[hit].lstrip())
        d = next((k for k in range(hit, -1, -1) if re.match(r"\s*(?:async\s+def|def|class)\s+\w+", ls[k]) and (len(ls[k]) - len(ls[k].lstrip()) < ind or k == hit)), None)
        txt = ([ls[d].rstrip()[:100]] if d is not None and d != hit else []) + [ls[hit].rstrip()[:100]]
        return {"f": fl[0], "h": hit + 1, "t": "\n".join(txt), "calm": 1}

    for a, b in order:
        k = frozenset((a, b))
        if k in done or a == b:
            continue
        done.add(k)
        w = find(a, b) or find(b, a)
        if not w:
            continue
        size += len(w["t"])
        if size > cap:
            break
        out["edge:%s|%s" % (a, b)] = w
    return out


def code_index(tool_names=(), cap=140_000, node_ids=(), edges=()):
    """Kod penceresi için GERÇEK kaynak parçaları: stage kancaları (agent/loop.py) + araç fonksiyonları.
    Sayfa yalnız gösterir; dosya yazmaz/çalıştırmaz. Boyut cap'i ile sınırlı (token/sayfa tedbiri)."""
    out = {}
    try:
        loop = (ROOT / "agent" / "loop.py").read_text(encoding="utf-8").split("\n")
        for i, l in enumerate(loop):
            m = _STAGE_RE.search(l)
            if m and "stage:" + m.group(1) not in out:
                out["stage:" + m.group(1)] = _win(loop, i, "agent/loop.py")
    except OSError:
        pass
    fn = {}
    for t in tool_names:
        for c in (t, "tool_" + t, t + "_tool", "_" + t):
            fn.setdefault(c, t)
    if fn:
        for d in ("tools", "agent"):
            for p in sorted((ROOT / d).glob("*.py")):
                try:
                    ls = p.read_text(encoding="utf-8").split("\n")
                except (OSError, UnicodeDecodeError):
                    continue
                for i, l in enumerate(ls):
                    m = _DEF_RE.match(l)
                    if m and m.group(1) in fn and "tool:" + fn[m.group(1)] not in out:
                        out["tool:" + fn[m.group(1)]] = _win(ls, i, d + "/" + p.name, 1, 14)
    size = 0
    for k in list(out):
        size += len(out[k]["t"])
        if size > cap:
            del out[k]
    out.update(_node_code(node_ids))
    out.update(_edge_code(edges))
    return out



SHORT_LIVE = "SHORT=/[?&]short/.test(location.search)"


def render(data, live=False):
    tpl = (Path(__file__).parent / "beyin_template.html").read_text(encoding="utf-8")
    data_js = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    code_js = json.dumps(code_index([str(n.get("id"))[5:] for n in (data or {}).get("nodes", []) if str(n.get("id", "")).startswith("tool:")], node_ids=[n.get("id") for n in (data or {}).get("nodes", [])], edges=(data or {}).get("edges", [])), ensure_ascii=False).replace("<", "\\u003c")
    # Tek geçişte, SIRAYLA ve YALNIZ şablondaki sentinel'leri değiştir. Enjekte edilen
    # JSON (ör. exec.src içindeki bu dosyanın kaynağı) aynı sentinel metnini içerebilir;
    # re.sub değiştirilen metni yeniden taramadığından bu güvenli (zincirleme replace bozuyordu).
    subs = {"/*DATA*/null": data_js, "/*CODE*/{}": code_js, "/*LIVE*/false": ("true" if live else "false")}
    pat = re.compile("|".join(re.escape(k) for k in subs))
    out = pat.sub(lambda m: subs[m.group(0)], tpl)
    if live:
        # canli beyin VARSAYILAN normal tam graf (kullanici tercihi 2026-12-07: Pages gorunumu daha sade/guzel); video/HUD opt-in: ?short
        det = "SHORT=/short/.test(location.search)"
        assert det in out
        out = out.replace(det, SHORT_LIVE, 1)
    return out


SYS = ("Sen bu deponun (Losmanchos, Termux'ta çalışan otonom LLM ajanı) 'beyin' sayfasındaki yardımcısın. "
       "Kısa, Türkçe, somut cevap ver. Hiçbir isteğe 'yapamam' deme; iş yapmak için yanıtının EN SONUNA, her biri AYRI satırda, şu komutlardan yaz (kullanıcı görmez, sistem çalıştırır ve git'e commit eder):\n"
       '@@BEYIN {"op":"set","name":"ad","color":"mavi|#hex","shape":"circle|triangle|square|diamond|hex|star","glow":true,"anim":"blink|rainbow","colors":["#ff2dff","#0a84ff"],"links":["agent.loop"],"note":"kısa"}  '
       "-> grafa nokta ekler/günceller (aynı isimde yalnız yazdığın alanlar değişir). Silmek: @@BEYIN {\"op\":\"remove\",\"name\":\"ad\"}\n"
       "@@GOREV <ajanın yapacağı kod/özellik işi, net ve kısa>  -> nokta komutuyla olmayan HER değişiklik (yeni özellik, davranış, dosya) ajana görev olarak verilir; ajan kodu yazar, test eder, commit eder.\n"
       "Yalnız kullanıcı gerçekten değişiklik istediğinde komut yaz; soru/sohbette yazma. Komutu yazdığını yanıtta kısaca söyle.")
_CLIENT = []


def _client():
    sys.path.insert(0, str(ROOT))
    from agent.client import make_client
    if not _CLIENT:
        _CLIENT.append(make_client())
    return _CLIENT[0]


def _node_ctx(node_id):
    """Sayfada seçili düğüm + son değişiklikler -> LLM'e kısa bağlam (yalnız ad/sayı/yol; dosya içeriği YOK)."""
    d = build()
    parts = []
    nid = str(node_id or "")[:80]
    n = next((x for x in d["nodes"] if x["id"] in (nid, "tool:" + nid)), None) if nid else None
    if n:
        i = n["id"]
        ins = [e["s"] for e in d["edges"] if e["t"] == i][:10]
        outs = [e["t"] for e in d["edges"] if e["s"] == i][:10]
        parts.append("Sayfada seçili düğüm: %s (%s, %s satır). Gelen: %s. Giden: %s.%s" % (
            i, n.get("reg"), n.get("lines"), ", ".join(ins) or "yok", ", ".join(outs) or "yok",
            (" Açıklama: " + n["doc"]) if n.get("doc") else ""))
    ch = d.get("changes") or {}
    if ch.get("dirty"):
        parts.append("Commit edilmemiş dosyalar: " + ", ".join("%s (+%d -%d)" % (c["f"], c["add"], c["del"]) for c in ch["dirty"][:8]))
    if ch.get("commits"):
        parts.append("Son commitler: " + " | ".join(c["h"] + " " + c["s"] for c in ch["commits"][:3]))
    return "\n".join(parts)


def _mentions(text, nodes, limit=8):
    """Yanıtta adı geçen modül/araç düğümleri (sayfada ışık yansın): 'agent.loop', 'loop.py', araç adı."""
    low = str(text or "").lower()
    out = []
    for n in nodes:
        i = n["id"]
        if n.get("kind") == "mod":
            keys = {i.lower(), i.split(".")[-1].lower() + ".py"}
        elif n.get("kind") == "tool":
            keys = {i[5:].lower()}
        else:
            continue
        if any(len(k) >= 5 and k in low for k in keys):
            out.append(i)
        if len(out) >= limit:
            break
    return out


_WEBQ = re.compile(
    r"\b(ara|arat|bul|güncel|guncel|son dakika|haber|nedir|kimdir|kim|ne zaman|"
    r"nerede|resim|görsel|gorsel|internet|web|fiyat|kaç|kac|wikipedia|site|link)\b",
    re.I)


def _web_ctx(q):
    """Soru dış/güncel bilgi istiyorsa agent.web_search ile KISA web bağlamı getirir.
    Beyin sohbeti artık düz LLM değil — gap görünce kendi web aracını kullanır
    (yaparken öğrenme). Tetik kelime yoksa veya ağ hatasında sessizce boş döner."""
    try:
        if not q or not _WEBQ.search(q):
            return ""
        sys.path.insert(0, str(ROOT))
        from agent import web_search
        r = web_search.search_web(q, max_results=3)
        if r and "sonuc yok" not in r:
            return "İnternet araması (web_search aracı):\n" + r[:800]
    except Exception:  # noqa: BLE001
        pass
    return ""


_CODEQ = re.compile(
    r"\b(fonksiyon|modül|modul|dosya|kod|sınıf|sinif|import|tanımlı|tanimli|"
    r"çağır|cagir|çağrıl|cagril|nerede|ne yapar|ne yapıyor|ne yapiyor|"
    r"nasıl çalış|nasil calis|kaç satır|kac satir|hangi test)\b|\.py\b|\b[a-z_]{2,}\.[a-z_]{2,}\b",
    re.I)


def _code_ctx(q):
    """Soru kodla ilgiliyse codegraph ile KISA grounding getirir (yol/satır/özet/import —
    DOSYA İÇERİĞİ YOK, _node_ctx gizlilik kuralıyla aynı). Beyin sohbeti kod sorusunda
    artık halüsinasyon etmesin, kendi kod-graf aracını kullansın. Tetiksiz/hatada sessiz boş."""
    try:
        if not q or not _CODEQ.search(q):
            return ""
        sys.path.insert(0, str(ROOT))
        from agent import codegraph as cg
        nodes = cg.load_nodes(ROOT)
        toks = re.findall(r"[A-Za-z_][\w.]{2,}", q)
        dotted = [t for t in toks if "." in t]           # loop.py / agent.loop: en güçlü ipuçları
        cand = dotted or toks
        seen, hits = set(), []
        for t in cand[:6] or [q]:
            for rel in cg.find_nodes(nodes, t, limit=4):
                if rel not in seen:
                    seen.add(rel)
                    hits.append(rel)
            if len(hits) >= 4:
                break
        if not hits:
            return ""
        lines = ["Kod grafı (codegraph aracı — dosya içeriği değil, yalnız harita):"]
        for rel in hits[:4]:
            n = nodes.get(rel) or {}
            imp = ", ".join((n.get("imports") or [])[:4]) or "-"
            by = ", ".join((n.get("imported_by") or [])[:4]) or "-"
            s = (n.get("summary") or "").strip().replace("\n", " ")[:110]
            lines.append(f"- {rel} ({n.get('lines', '?')} satır, kind={n.get('kind')}): {s} · import:{imp} · kullanan:{by}")
        return "\n".join(lines)[:900]
    except Exception:  # noqa: BLE001
        return ""


def _prompt(q, hist, node=None):
    ctx = "".join(f"{'Kullanıcı' if h.get('role') == 'user' else 'Asistan'}: {str(h.get('content', ''))[:600]}\n"
                  for h in (hist or [])[-6:])
    try:
        extra = _node_ctx(node)
    except Exception:  # noqa: BLE001
        extra = ""
    for part in (_code_ctx(q), _web_ctx(q)):
        if part:
            extra = (extra + "\n" if extra else "") + part
    return (extra + "\n" if extra else "") + f"{ctx}Kullanıcı: {q}"


def answer_stream(q, hist=None, node=None):
    """Ajanın kendi LLM istemcisiyle parça parça (akışlı) cevap üretir. Hata -> ValueError(mesaj)."""
    prompt = _prompt(q, hist, node)
    try:
        for ch in _client().complete(prompt, SYS, task_type="chat"):
            yield ch
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"LLM hatası: {str(e)[:200]}")


def answer(q, hist=None, node=None):
    """Ajanın kendi LLM istemcisiyle (make_client) cevap üret. Hata -> ValueError(mesaj)."""
    return "".join(answer_stream(q, hist, node)).strip()


def add_task(text):
    sys.path.insert(0, str(ROOT))
    from agent import autopilot
    return autopilot.add_task(text, sync=True)


def handler_classes():
    """(Server, Handler) — beyin sayfa/sohbet/görev sunucusu; başka sunucular alt-sınıflayabilir."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from socketserver import ThreadingMixIn
    import threading
    lock = threading.Lock()

    class _S(ThreadingMixIn, HTTPServer):  # akışlı sohbet sırasında poll istekleri bloklanmasın
        daemon_threads = True

    class H(BaseHTTPRequestHandler):
        def _host_ok(self):
            h = (self.headers.get("Host") or "").split(":")[0]
            o = self.headers.get("Origin")
            return h in ("127.0.0.1", "localhost") and (not o or o.split("://")[-1].split(":")[0] in ("127.0.0.1", "localhost"))

        def _send(self, code, body, ct="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ct)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode())

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, {"error": "yasak"})
            if self.path.startswith("/data.json"):
                return self._send(200, json.dumps(build(), ensure_ascii=False).encode())
            if self.path.startswith("/events.json"):  # hafif (git/AST yok): sayfa 1 sn'de bir sorar
                return self._send(200, {"events": _events(), "signals": read_traces()})
            self._send(200, render(None, live=True).encode(), "text/html; charset=utf-8")

        def _stream_ask(self, q, hist, node):
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            def w(o):
                self.wfile.write((json.dumps(o, ensure_ascii=False) + "\n").encode())
                self.wfile.flush()
            got = []
            try:
                with lock:
                    for ch in answer_stream(q, hist, node):
                        got.append(ch)
                        w({"t": ch})
                clean, acts = _apply_directives("".join(got))
                w({"done": True, "nodes": _mentions(clean, build()["nodes"]), "clean": clean, "actions": acts})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except ValueError as e:
                w({"error": str(e)})
            except Exception as e:  # noqa: BLE001
                w({"error": str(e)[:200]})

        def do_POST(self):
            if not self._host_ok() or "json" not in (self.headers.get("Content-Type") or ""):
                return self._send(403, {"error": "yasak"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > 8192:
                return self._send(413, {"error": "çok büyük"})
            try:
                d = json.loads(self.rfile.read(n) or b"{}")
                if self.path in ("/ask", "/task"):
                    _touch_user()
                if self.path == "/ask":
                    q = str(d.get("q", "")).strip()[:2000]
                    if not q:
                        return self._send(400, {"error": "boş soru"})
                    hl = d.get("hist") if isinstance(d.get("hist"), list) else []
                    if d.get("stream"):
                        return self._stream_ask(q, hl, str(d.get("node", ""))[:80])
                    with lock:
                        return self._send(200, {"text": answer(q, hl)})
                if self.path == "/task":
                    t = str(d.get("text", "")).strip()[:500]
                    if not t:
                        return self._send(400, {"error": "boş görev"})
                    return self._send(200, {"id": add_task(t)})
                self._send(404, {"error": "yok"})
            except ValueError as e:
                self._send(200, {"error": str(e)})
            except Exception as e:  # noqa: BLE001
                self._send(500, {"error": str(e)[:200]})

        def log_message(self, *a):
            pass
    return _S, H


def serve(port):
    _S, H = handler_classes()
    print(f"beyin canlı: http://127.0.0.1:{port}  (sohbet: /ask [akışlı], görev: /task)")
    _S(("127.0.0.1", port), H).serve_forever()


def _start_fetcher(every=10):
    """--serve: 10 sn'de bir sessiz 'git fetch' -> başka oturumun (Claude/Termux) push'ladığı commitler sayfada canlı görünür.
    Özel repoda token gerekir: livesync.token() (GH_TOKEN/state/gh_token) varsa extraHeader ile. LOS_BEYIN_FETCH=0 kapatır."""
    import os
    import threading
    import time
    if os.environ.get("LOS_BEYIN_FETCH", "1") == "0":
        return

    def loop():
        while True:
            try:
                from agent import livesync
                if livesync.token():
                    livesync._git("fetch", "-q", "origin", auth=True, timeout=25)
                else:
                    subprocess.run(["git", "fetch", "-q", "origin"], cwd=str(ROOT), capture_output=True, timeout=25)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(every)
    threading.Thread(target=loop, daemon=True).start()


def _maybe_start_evolve():
    """--serve: LOS_BEYIN_EVOLVE=1 ise SÜREKLI öz-geliştirme (agent.idle_evolve) arka planda çalışır;
    her başarılı tur git'e commit'lenir (KALICI, livesync). Gated: test+hakem kapısı, saatlik sınır,
    başarısızsa otomatik revert. Varsayılan KAPALI (otomatik commit açık rıza ister).
    Hız: LOS_IDLE_SECS (boşta eşiği), LOS_IDLE_MAXHR (saatlik üst sınır)."""
    import os
    if os.environ.get("LOS_BEYIN_EVOLVE", "0") != "1":
        return
    try:
        from agent import idle_evolve
        idle_evolve.start(is_busy=lambda: False, write=lambda s: sys.stdout.write(s))
    except Exception as e:  # noqa: BLE001
        print("sürekli evrim başlatılamadı:", str(e)[:200])


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] == "--serve":
        _start_fetcher()
        _maybe_start_evolve()
        serve(int(a[1]) if len(a) > 1 else 8099)
        return 0
    if a and a[0] in ("set", "rm"):
        try:
            if a[0] == "rm":
                g = custom_remove(" ".join(a[1:]))
            else:
                spec = json.loads(a[1]) if len(a) > 1 else {}
                g = custom_set(spec)
            print(_git_txt(g) + " · " + g.get("name", ""))
            return 0
        except (ValueError, json.JSONDecodeError) as e:
            print("hata: %s" % e)
            return 2
    out = Path(a[0]) if a else ROOT / "reports" / "beyin.html"
    data = build()
    data["changes"]["dirty"] = []  # statik görüntüde "commit edilmemiş" listesi commit sonrası eskir; yalnız --serve canlı gösterir
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data), encoding="utf-8")
    (ROOT / "reports" / "beyin.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    s = data["stats"]
    print(f"{out}: {s['nodes']} nöron, {s['edges']} sinaps, {s['tools']} araç, {len(data['signals'])} sinyal, yeni: {s['born_nodes']}n/{s['born_edges']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
