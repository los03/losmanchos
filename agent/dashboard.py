# -*- coding: utf-8 -*-
"""Canlı GRAF panosu — yalnız stdlib. `python -m agent.dashboard [port]` → http://127.0.0.1:8099

/data.json: board/events.jsonl'den düğümler (görev/ajan/commit) ve kenarlar (claim, yeniden, commit).
Sayfa tek HTML, düz JS+SVG, 5 sn'de bir /data.json'u çeker. Salt okunur; yalnız 127.0.0.1."""
import json
import subprocess
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT = 8099
_MARK = {"open": "…", "claimed": "…", "done": "✓", "fail": "✗", "cancelled": "–"}


def _ts(s):
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None


def _short(text, n=40):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n - 1] + "…"


def _tasks(events):
    """Olay günlüğünden görevler (fold'dan bağımsız: 'fail' ayrı durum olarak gösterilir)."""
    tasks = {}
    for e in events:
        ev, tid, who, ts = e.get("ev"), e.get("id"), e.get("who", ""), _ts(e.get("ts", ""))
        if ts is None or not tid:
            continue
        if ev == "add":
            if tid not in tasks:
                tasks[tid] = {"id": tid, "text": e.get("text", ""), "by": who, "status": "open",
                              "owner": "", "added": ts, "claims": [], "start": None, "end": None, "note": ""}
            continue
        t = tasks.get(tid)
        if not t:
            continue
        if ev == "claim" and t["status"] in ("open", "claimed"):
            t.update(status="claimed", owner=who, start=ts)
            t["claims"].append(who)
        elif ev == "cancel" and t["status"] in ("open", "claimed"):
            t.update(status="cancelled", end=ts)
        elif ev in ("done", "fail", "release") and t["status"] == "claimed" and t["owner"] == who:
            t["note"] = e.get("note", "")
            if ev == "release":
                t.update(status="open", owner="")
            else:
                t.update(status="done" if ev == "done" else "fail", end=ts)
                # fail sonrası görev yeniden açılabilir; pencere yine de saklanır
    return tasks


def _commits(root, limit=60):
    try:
        p = subprocess.run(["git", "log", f"-{limit}", "--format=%h%x09%cI%x09%s"], cwd=str(root),
                           capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return []
    out = []
    for ln in p.stdout.splitlines():
        parts = ln.split("\t", 2)
        if len(parts) == 3 and (ts := _ts(parts[1])):
            out.append({"hash": parts[0], "ts": ts, "msg": parts[2]})
    return out


def build_graph(events, commits=()):
    """Saf fonksiyon: (olaylar, commitler) → {"nodes": [...], "edges": [...]}."""
    tasks = _tasks(events)
    nodes, edges, agents = [], [], {}
    for t in tasks.values():
        nodes.append({"id": "t:" + t["id"], "kind": "task", "label": _short(t["text"]),
                      "text": t["text"], "status": t["status"], "mark": _MARK.get(t["status"], "?"),
                      "owner": t["owner"], "note": t["note"]})
        for w in dict.fromkeys(t["claims"]):
            agents[w] = True
            edges.append({"from": "a:" + w, "to": "t:" + t["id"], "kind": "claim"})
    for w in agents:
        nodes.append({"id": "a:" + w, "kind": "agent", "label": w, "who": w, "status": "agent", "mark": "●"})
    seen = {}
    for t in sorted(tasks.values(), key=lambda x: x["added"]):
        key = " ".join(t["text"].split()).lower()
        if key in seen:
            edges.append({"from": "t:" + seen[key], "to": "t:" + t["id"], "kind": "yeniden"})
        seen[key] = t["id"]
    for c in commits:
        if c["msg"].startswith("board:"):
            continue
        hit = [t for t in tasks.values() if t["start"] and t["end"] and t["start"] <= c["ts"] <= t["end"]]
        if hit:
            nodes.append({"id": "c:" + c["hash"], "kind": "commit", "label": c["hash"], "text": c["msg"],
                          "status": "commit", "mark": "◆"})
            for t in hit:
                edges.append({"from": "t:" + t["id"], "to": "c:" + c["hash"], "kind": "commit"})
    return {"nodes": nodes, "edges": edges}


def _root():
    from config import CONFIG
    return Path(CONFIG.base_dir)


def data():
    from agent import autopilot
    return build_graph(autopilot.read_events(), _commits(_root()))


PAGE = """<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Los · graf</title>
<style>
:root{--bg:#fff;--fg:#111;--mut:#667;--card:#f2f3f7;--open:#8a8f9c;--claimed:#d98a00;--done:#1a9b4b;--fail:#d6372c;--cancelled:#b0b4bd;--agent:#3a6df0;--commit:#8a4fd6}
@media(prefers-color-scheme:dark){:root{--bg:#10121a;--fg:#e8eaf0;--mut:#8b90a0;--card:#1b1e2a}}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);font:14px system-ui,sans-serif}
#top{padding:8px 12px;display:flex;gap:10px;align-items:center;font-size:12px;color:var(--mut)}
svg{width:100%;height:calc(100% - 150px);touch-action:manipulation}
#info{position:fixed;left:0;right:0;bottom:0;height:110px;overflow:auto;background:var(--card);padding:10px 14px;box-sizing:border-box}
text{fill:var(--fg);font-size:11px;pointer-events:none}.mk{font-size:14px;font-weight:700;fill:#fff}
line{stroke:var(--mut);stroke-opacity:.5}line.claim{stroke:var(--agent)}line.yeniden{stroke-dasharray:4 3;stroke:var(--fail)}line.commit{stroke:var(--commit)}
</style></head><body><div id="top"><b>Los graf</b><span id="st">…</span></div>
<svg id="g"></svg><div id="info">Düğüme dokun.</div>
<script>
const C=s=>getComputedStyle(document.documentElement).getPropertyValue('--'+s).trim()||'#888';
let pos={};
function layout(d,W,H){const cols={agent:[],task:[],commit:[]};d.nodes.forEach(n=>cols[n.kind].push(n));
 const xs={agent:W*.1,task:W*.34,commit:W*.9};
 for(const k in cols){const a=cols[k];a.forEach((n,i)=>{pos[n.id]={x:xs[k],y:30+(i+.5)*(H-60)/Math.max(a.length,1)}})}}
function esc(s){return String(s==null?'':s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function draw(d){const g=document.getElementById('g'),W=g.clientWidth,H=Math.max(g.clientHeight,d.nodes.length*22);
 g.setAttribute('viewBox','0 0 '+W+' '+H);layout(d,W,H);let h='';
 d.edges.forEach(e=>{const a=pos[e.from],b=pos[e.to];if(a&&b)h+=`<line class="${e.kind}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}"/>`});
 d.nodes.forEach((n,i)=>{const p=pos[n.id];
  const lab=n.kind==='task'?esc(n.label.slice(0,24)):n.kind==='agent'?esc(n.label.replace(/^termux-localhost-?/,'tx-').slice(0,12)):esc(n.label);
  const lx=n.kind==='task'?p.x+18:p.x, ly=n.kind==='task'?p.y+4:p.y+24, an=n.kind==='task'?'start':'middle';
  h+=`<g data-i="${i}" style="cursor:pointer"><circle cx="${p.x}" cy="${p.y}" r="11" fill="${C(n.status)}"/><text class="mk" x="${p.x}" y="${p.y+5}" text-anchor="middle">${esc(n.mark)}</text><text x="${lx}" y="${ly}" text-anchor="${an}">${lab}</text></g>`});
 g.innerHTML=h;g.querySelectorAll('g').forEach(el=>el.onclick=()=>{const n=d.nodes[el.dataset.i];
  document.getElementById('info').innerHTML=`<b>${esc(n.mark)} ${esc(n.kind)} · ${esc(n.status)}</b><br>${esc(n.text||n.label)}`+(n.owner?`<br>sahip: ${esc(n.owner)}`:'')+(n.note?`<br>not: ${esc(n.note)}`:'')})}
async function tick(){try{const d=await (await fetch('/data.json')).json();draw(d);
 document.getElementById('st').textContent=d.nodes.length+' düğüm · '+d.edges.length+' kenar · '+new Date().toLocaleTimeString()}catch(e){document.getElementById('st').textContent='bağlantı yok'}}
tick();setInterval(tick,5000);
</script></body></html>"""


class _H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        b = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            return self._send(200, PAGE, "text/html")
        if path == "/data.json":
            try:
                return self._send(200, json.dumps(data(), ensure_ascii=False), "application/json")
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)[:200]}), "application/json")
        self._send(404, "yok", "text/plain")

    def log_message(self, *a):
        pass


def serve(port=PORT):
    srv = HTTPServer(("127.0.0.1", port), _H)
    print(f"graf panosu: http://127.0.0.1:{port}  (durdur: Ctrl+C)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else PORT)
