# -*- coding: utf-8 -*-
"""Görev grafı: board/events.jsonl + git log -> düğüm/kenar JSON ve tek dosyalık HTML (SVG, derleme yok).
Kullanım:  python -m tools.board_graph [çıktı.html] [son_N_görev=14]   (varsayılan reports/gorev-grafi.html)\n           python -m tools.board_graph --serve [port=8098]   (canlı: 3 sn'de bir yenilenir)
Düğümler: görev (durum open/claimed/done/cancelled, başarısız deneme sayısı), ajan (actions/termux/claude), commit.
Kenarlar: ajan->görev 'claim'; görev->görev 'yeniden' (aynı metin yeniden eklendi); görev->commit (zaman penceresi)."""
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _agent(w: str) -> str:
    return "actions" if w.startswith("actions") else ("claude" if w.startswith("claude") else "termux")


def build(last_n: int = 14, events=None, commits=None) -> dict:
    if events is None:
        events = [json.loads(l) for l in (ROOT / "board" / "events.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    T = {}
    for e in events:
        t = T.setdefault(e["id"], {"id": e["id"], "text": "", "st": "open", "who": [], "t0": None, "t1": None, "fails": 0})
        k = e["ev"]
        if k == "add":
            t["text"] = e.get("text", "")
        elif k == "claim":
            t["st"], t["t0"] = "claimed", e["ts"]
            if e["who"] not in t["who"]:
                t["who"].append(e["who"])
        elif k == "done":
            t["st"], t["t1"] = "done", e["ts"]
        elif k == "fail":
            t["fails"] += 1
            t["st"], t["t1"] = "open", e["ts"]
        elif k == "release":
            t["st"] = "open"
        elif k == "cancel":
            t["st"], t["t1"] = "cancelled", e["ts"]
    tasks = [t for t in T.values() if t["text"]][-last_n:]
    if commits is None:
        out = subprocess.run(["git", "log", "--format=%h|%aI|%s", "-120"], capture_output=True, text=True, cwd=str(ROOT)).stdout
        commits = []
        for l in out.splitlines():
            h, a, s = l.split("|", 2)
            if not s.startswith("board:"):
                commits.append((h, dt.datetime.fromisoformat(a).timestamp(), s))
    ts = lambda x: dt.datetime.fromisoformat(x).timestamp()
    nodes, edges, ag, seen = [], [], set(), {}
    for t in tasks:
        nodes.append({"k": "t", "id": t["id"], "st": t["st"], "fails": t["fails"], "text": t["text"], "label": "#" + t["id"]})
        for w in t["who"]:
            a = _agent(w)
            ag.add(a)
            edges.append({"a": a, "b": t["id"], "r": "claim"})
        n = re.sub(r"\W+", "", t["text"].lower())[:80]
        if n in seen:
            edges.append({"a": seen[n], "b": t["id"], "r": "yeniden"})
        seen[n] = t["id"]
        if t["t0"]:
            lo = ts(t["t0"])
            hi = ts(t["t1"]) if t["t1"] else lo + 900
            for h, c, s in commits:
                if lo - 30 <= c <= hi + 120:
                    nodes.append({"k": "c", "id": h, "text": s, "label": h})
                    edges.append({"a": t["id"], "b": h, "r": "commit"})
    for a in sorted(ag):
        nodes.append({"k": "a", "id": a, "label": a, "text": "ajan: " + a})
    uniq = {}
    for n in nodes:
        uniq.setdefault((n["k"], n["id"]), n)
    return {"nodes": list(uniq.values()), "edges": edges, "ts": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}


def render(data: dict, live: bool = False) -> str:
    tpl = (ROOT / "tools" / "board_graph_template.html").read_text(encoding="utf-8")
    return (tpl.replace("__LIVE__", "true" if live else "false")
            .replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace("__TS__", data["ts"]))


def _serve(port: int = 8098, last_n: int = 14) -> None:
    """Canlı sürüm: / sayfa, /data.json her istekte taze veri (sayfa 3 sn'de bir yeniler). Yalnız 127.0.0.1."""
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                if self.path.startswith("/data.json"):
                    body, ct = json.dumps(build(last_n), ensure_ascii=False).encode(), "application/json"
                elif self.path in ("/", "/index.html"):
                    body, ct = render(build(last_n), live=True).encode(), "text/html; charset=utf-8"
                else:
                    self.send_error(404)
                    return
            except Exception as e:  # noqa: BLE001
                self.send_error(500, str(e)[:80])
                return
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    print(f"canlı görev grafı: http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--serve":
        _serve(int(sys.argv[2]) if len(sys.argv) > 2 else 8098)
        raise SystemExit
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "reports" / "gorev-grafi.html"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 14
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(build(n)), encoding="utf-8")
    print("yazıldı:", out)
