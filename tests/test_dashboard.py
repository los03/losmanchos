"""agent/dashboard.py: veri üreten saf fonksiyon + HTTP uçları."""
import json
import threading
import urllib.request
from datetime import datetime, timedelta
from http.server import HTTPServer

from agent import dashboard as d

T0 = datetime(2026, 11, 28, 10, 0, 0)


def ev(kind, tid, who="", mins=0, **kw):
    return {"ts": (T0 + timedelta(minutes=mins)).isoformat(), "ev": kind, "id": tid, "who": who, **kw}


def test_dugum_durumlari_ve_simgeler():
    evs = [ev("add", "a", "u", text="görev A"), ev("add", "b", "u", mins=1, text="görev B"),
           ev("add", "c", "u", mins=2, text="görev C"), ev("add", "e", "u", mins=3, text="görev E"),
           ev("claim", "b", "X", mins=4), ev("done", "b", "X", mins=5, note="ok"),
           ev("claim", "c", "X", mins=6), ev("fail", "c", "X", mins=7, note="kırık"),
           ev("add", "f", "u", mins=8, text="görev F"), ev("cancel", "f", "u", mins=9)]
    g = d.build_graph(evs)
    st = {n["id"]: (n["status"], n["mark"]) for n in g["nodes"] if n["kind"] == "task"}
    assert st["t:a"] == ("open", "…") and st["t:b"] == ("done", "✓")
    assert st["t:c"] == ("fail", "✗") and st["t:f"] == ("cancelled", "–")
    assert {n["id"] for n in g["nodes"] if n["kind"] == "agent"} == {"a:X"}
    assert {"from": "a:X", "to": "t:b", "kind": "claim"} in g["edges"]


def test_ayni_metin_yeniden_kenari():
    evs = [ev("add", "a", text="Aynı  Görev"), ev("add", "b", mins=5, text="aynı görev")]
    g = d.build_graph(evs)
    assert {"from": "t:a", "to": "t:b", "kind": "yeniden"} in g["edges"]


def test_commit_claim_done_penceresindeyse_baglanir():
    evs = [ev("add", "a", text="x"), ev("claim", "a", "X", mins=1), ev("done", "a", "X", mins=10)]
    cm = [{"hash": "abc1234", "ts": T0 + timedelta(minutes=5), "msg": "autopilot(#a): x"},
          {"hash": "bbb", "ts": T0 + timedelta(minutes=6), "msg": "board: done a"},
          {"hash": "ccc", "ts": T0 + timedelta(minutes=30), "msg": "pencere dışı"}]
    g = d.build_graph(evs, cm)
    assert [n["id"] for n in g["nodes"] if n["kind"] == "commit"] == ["c:abc1234"]
    assert {"from": "t:a", "to": "c:abc1234", "kind": "commit"} in g["edges"]


def test_bos_ve_bozuk_olay():
    assert d.build_graph([]) == {"nodes": [], "edges": []}
    assert d.build_graph([{"ev": "add", "id": "a", "ts": "bozuk"}, {"ev": "claim"}])["nodes"] == []


def test_kisa_metin():
    assert len(d._short("x" * 100)) == 40 and d._short("a\n b") == "a b"


def test_http_uclari(monkeypatch):
    monkeypatch.setattr(d, "data", lambda: {"nodes": [], "edges": []})
    srv = HTTPServer(("127.0.0.1", 0), d._H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        html = urllib.request.urlopen(base + "/").read().decode()
        assert "/data.json" in html and "setInterval(tick,5000)" in html and "prefers-color-scheme" in html
        assert json.loads(urllib.request.urlopen(base + "/data.json").read()) == {"nodes": [], "edges": []}
    finally:
        srv.shutdown()
