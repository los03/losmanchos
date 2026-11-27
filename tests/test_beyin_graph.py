import json
from tools import beyin_graph as bg


def test_build_dugum_sinaps_ve_arac(tmp_path):
    d = bg.build(prev_path=tmp_path / "yok.json")
    ids = {n["id"] for n in d["nodes"]}
    assert "agent.loop" in ids and "ext:LLM" in ids and "ext:KULLANICI" in ids
    assert d["stats"]["tools"] > 10
    assert all(e["s"] in ids and e["t"] in ids for e in d["edges"])
    assert d["stats"]["born_nodes"] == 0  # ilk koşuda "yeni" yok


def test_yeni_sinaps_dogar(tmp_path):
    d1 = bg.build(prev_path=tmp_path / "yok.json")
    prev = dict(d1, edges=d1["edges"][:-3], nodes=d1["nodes"][:-1])
    p = tmp_path / "prev.json"
    p.write_text(json.dumps(prev), encoding="utf-8")
    d2 = bg.build(prev_path=p)
    assert d2["stats"]["born_edges"] == 3 and d2["stats"]["born_nodes"] == 1


def test_sinyal_metin_sizdirmaz(tmp_path, monkeypatch):
    (tmp_path / "state").mkdir()
    sir = "ghp_" + "A" * 30
    (tmp_path / "state" / "traces.jsonl").write_text(json.dumps(
        {"kind": "call", "ts": "t", "purpose": "chat", "model": "m", "prompt": sir, "system": "s", "response": "r" * 7, "secs": 1.5, "ok": True}) + "\n")
    monkeypatch.setattr(bg, "ROOT", tmp_path)
    s = bg.read_traces()
    assert s[0]["in"] == len(sir) + 1 and s[0]["out"] == 7
    assert sir not in json.dumps(s)


def test_render_gomulu_veri():
    html = bg.render({"nodes": [], "edges": [], "signals": [], "stats": {}, "generated": "x"})
    assert "/*DATA*/null" not in html and "const LIVE=false" in html


def test_olay_gunlugu_arac_cagrisi(tmp_path, monkeypatch):
    from tools import beyin_events as be
    monkeypatch.setattr(be, "ROOT", tmp_path)
    be.log("tool", name="read_file", ok=True, secs=0.1, gizli=["liste-yazilmaz"])
    ev = be.read()
    assert ev[0]["name"] == "read_file" and "gizli" not in ev[0]
    monkeypatch.setenv("LOS_BEYIN", "0")
    be.log("tool", name="x")
    assert len(be.read()) == 1


def test_registry_cagri_olay_yazar(tmp_path, monkeypatch):
    from tools import beyin_events as be
    from tools.registry import ToolRegistry
    monkeypatch.setattr(be, "ROOT", tmp_path)
    r = ToolRegistry()
    name = next(t["name"] for t in r.list_tools(respect_toolsets=False) if t["name"] == "list_skills")
    r.call(name)
    assert any(e.get("name") == name for e in be.read())


def _srv(monkeypatch):
    import threading
    from http.server import HTTPServer
    import http.server
    holder = {}
    orig = HTTPServer

    class S(orig):
        def __init__(self, addr, h):
            super().__init__(("127.0.0.1", 0), h)
            holder["s"] = self
    monkeypatch.setattr(http.server, "HTTPServer", S)
    t = threading.Thread(target=bg.serve, args=(0,), daemon=True)
    t.start()
    import time
    for _ in range(50):
        if "s" in holder:
            break
        time.sleep(0.05)
    return holder["s"]


def test_serve_ask_task_ve_guvenlik(monkeypatch):
    import http.client
    monkeypatch.setattr(bg, "answer", lambda q, h=None: "yanit:" + q)
    monkeypatch.setattr(bg, "add_task", lambda t: "abc123")
    s = _srv(monkeypatch)
    port = s.server_address[1]

    def req(method, path, body=None, host="127.0.0.1", ct="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", port)
        c.request(method, path, body=json.dumps(body) if body is not None else None,
                  headers={"Host": host, "Content-Type": ct})
        r = c.getresponse()
        return r.status, r.read().decode()
    assert req("POST", "/ask", {"q": "selam"}) == (200, json.dumps({"text": "yanit:selam"}, ensure_ascii=False))
    assert json.loads(req("POST", "/task", {"text": "x"})[1]) == {"id": "abc123"}
    assert req("POST", "/ask", {"q": "a"}, host="evil.com")[0] == 403
    assert req("POST", "/ask", {"q": "a"}, ct="text/plain")[0] == 403
    assert req("POST", "/ask", {"q": " "})[0] == 400
    assert req("GET", "/data.json")[0] == 200
    s.shutdown()


def _board(tmp_path, monkeypatch, evs):
    (tmp_path / "board").mkdir()
    (tmp_path / "board" / "events.jsonl").write_text("\n".join(json.dumps(e) for e in evs) + "\n", encoding="utf-8")
    monkeypatch.setattr(bg, "ROOT", tmp_path)


def test_agents_kim_ne_yapiyor(tmp_path, monkeypatch):
    import datetime as dt
    now = dt.datetime.now(dt.timezone.utc)
    ts = lambda m: (now - dt.timedelta(minutes=m)).isoformat()
    _board(tmp_path, monkeypatch, [
        {"ts": ts(50), "ev": "add", "id": "t1", "who": "x", "text": "bir"},
        {"ts": ts(49), "ev": "claim", "id": "t1", "who": "termux-h-1"},       # 45 dk'dan eski -> düşer
        {"ts": ts(9), "ev": "add", "id": "t2", "who": "x", "text": "iki " * 40},
        {"ts": ts(8), "ev": "claim", "id": "t2", "who": "actions-7"},          # sürüyor
        {"ts": ts(7), "ev": "add", "id": "t3", "who": "x", "text": "uc"},
        {"ts": ts(6), "ev": "claim", "id": "t3", "who": "claude-1"},
        {"ts": ts(5), "ev": "done", "id": "t3", "who": "claude-1"},            # bitti -> boşta
    ])
    a = bg._agents()
    assert set(a) == {"actions"} and a["actions"]["id"] == "t2" and len(a["actions"]["text"]) <= 60


def test_build_ajan_dugumleri_ve_json_serilesir(tmp_path):
    d = bg.build(prev_path=tmp_path / "yok.json")
    ids = {n["id"] for n in d["nodes"]}
    assert {"ajan:actions", "ajan:termux", "ajan:claude"} <= ids
    assert any(e["s"] == "ajan:actions" and e["t"] == "agent.autopilot" for e in d["edges"])
    assert isinstance(d["agents"], dict) and json.dumps(d)


def test_sayfada_noron_ve_akis_var():
    html = bg.render({"nodes": [], "edges": [], "signals": [], "stats": {}, "generated": "x"}, live=True)
    for k in ("function fire(", "function arrive(", 'id="feed"', "dinlenme", "onData(d,first)"):
        assert k in html


def test_sayfada_renk_sekil_ve_kapanir_sohbet():
    html = bg.render({"nodes": [], "edges": [], "signals": [], "stats": {}, "generated": "x"})
    for k in ('const FIX={"ext:KULLANICI"', "function shp(", 'id="dock"', ".dock.min .msgs", 'mk("set:"'):
        assert k in html, k
