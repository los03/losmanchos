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
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LLM_FILES = ("agent.client", "agent.openai_client", "agent.local_client", "agent.claude_client")
ROOT_PY = ("config", "guard", "selfheal", "losmanchos")
KEEP_DAYS = 7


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


def tools_info():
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
    return [{"name": t["name"], "file": t.get("file", ""), "doc": (t.get("doc") or "")[:140],
             "set": ts.get(t["name"], "?")} for t in reg]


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
            cur = None if sub.startswith("board:") else {"h": h, "ts": ts, "s": sub[:70], "r": H in remote, "files": []}
            if cur:
                commits.append(cur)
        elif cur is not None and l.strip():
            cur["files"].extend(_numstat([l]))
    for c in commits:
        c["files"] = c["files"][:30]
    return {"dirty": dirty[:max_files], "commits": commits[:8]}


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


def _events():
    try:
        from tools.beyin_events import read
        return read()
    except Exception:  # noqa: BLE001
        return []


def build(prev_path=None):
    mods = modules()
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
        nodes.append({"id": m, "kind": "mod", "reg": reg, "lines": lines})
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
    return {"generated": now, "nodes": nodes, "edges": edges, "signals": read_traces(), "events": _events(), "board": read_board(), "agents": agents, "changes": _changes(),
            "stats": {"nodes": len(nodes), "edges": len(edges), "tools": sum(n["kind"] == "tool" for n in nodes),
                      "born_nodes": sum("born" in n for n in nodes), "born_edges": sum("born" in e for e in edges)}}


def render(data, live=False):
    tpl = (Path(__file__).parent / "beyin_template.html").read_text(encoding="utf-8")
    return tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")).replace("/*LIVE*/false", "true" if live else "false")


SYS = ("Sen bu deponun (Losmanchos, Termux'ta çalışan otonom LLM ajanı) 'beyin' sayfasındaki yardımcısın. "
       "Kısa, Türkçe, somut cevap ver. Kod değiştirme; sadece açıkla ve öner.")
_CLIENT = []


def answer(q, hist=None):
    """Ajanın kendi LLM istemcisiyle (make_client) cevap üret. Hata -> ValueError(mesaj)."""
    sys.path.insert(0, str(ROOT))
    from agent.client import make_client
    if not _CLIENT:
        _CLIENT.append(make_client())
    ctx = "".join(f"{'Kullanıcı' if h.get('role') == 'user' else 'Asistan'}: {str(h.get('content', ''))[:600]}\n"
                  for h in (hist or [])[-6:])
    try:
        return "".join(_CLIENT[0].complete(f"{ctx}Kullanıcı: {q}", SYS, task_type="chat")).strip()
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"LLM hatası: {str(e)[:200]}")


def add_task(text):
    sys.path.insert(0, str(ROOT))
    from agent import autopilot
    return autopilot.add_task(text, sync=False)


def serve(port):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import threading
    lock = threading.Lock()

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
            self._send(200, render(None, live=True).encode(), "text/html; charset=utf-8")

        def do_POST(self):
            if not self._host_ok() or "json" not in (self.headers.get("Content-Type") or ""):
                return self._send(403, {"error": "yasak"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > 8192:
                return self._send(413, {"error": "çok büyük"})
            try:
                d = json.loads(self.rfile.read(n) or b"{}")
                if self.path == "/ask":
                    q = str(d.get("q", "")).strip()[:2000]
                    if not q:
                        return self._send(400, {"error": "boş soru"})
                    with lock:
                        return self._send(200, {"text": answer(q, d.get("hist") if isinstance(d.get("hist"), list) else [])})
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
    print(f"beyin canlı: http://127.0.0.1:{port}  (sohbet: /ask, görev: /task)")
    HTTPServer(("127.0.0.1", port), H).serve_forever()


def _start_fetcher(every=30):
    """--serve: 30 sn'de bir sessiz 'git fetch' -> başka oturumun push'ladığı commitler sayfada canlı görünür. LOS_BEYIN_FETCH=0 kapatır."""
    import os
    import threading
    import time
    if os.environ.get("LOS_BEYIN_FETCH", "1") == "0":
        return

    def loop():
        while True:
            try:
                subprocess.run(["git", "fetch", "-q", "origin"], cwd=str(ROOT), capture_output=True, timeout=25)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(every)
    threading.Thread(target=loop, daemon=True).start()


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] == "--serve":
        _start_fetcher()
        serve(int(a[1]) if len(a) > 1 else 8099)
        return 0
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
