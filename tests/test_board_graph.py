from tools import board_graph as bg


def test_build_and_render_sentetik():
    ev = [
        {"ts": "2026-11-27T01:00:00+00:00", "ev": "add", "id": "a1", "who": "x", "text": "gorev bir"},
        {"ts": "2026-11-27T01:01:00+00:00", "ev": "claim", "id": "a1", "who": "actions"},
        {"ts": "2026-11-27T01:02:00+00:00", "ev": "fail", "id": "a1", "who": "actions"},
        {"ts": "2026-11-27T01:03:00+00:00", "ev": "cancel", "id": "a1", "who": "claude-1"},
        {"ts": "2026-11-27T01:04:00+00:00", "ev": "add", "id": "a2", "who": "x", "text": "gorev bir"},
        {"ts": "2026-11-27T01:05:00+00:00", "ev": "claim", "id": "a2", "who": "termux-h-1"},
        {"ts": "2026-11-27T01:06:00+00:00", "ev": "done", "id": "a2", "who": "termux-h-1"},
    ]
    import datetime as dt
    c = [("abc1234", dt.datetime.fromisoformat("2026-11-27T01:05:30+00:00").timestamp(), "evrim: x")]
    d = bg.build(events=ev, commits=c)
    st = {n["id"]: n["st"] for n in d["nodes"] if n["k"] == "t"}
    assert st == {"a1": "cancelled", "a2": "done"}
    rel = {(e["a"], e["b"], e["r"]) for e in d["edges"]}
    assert ("a1", "a2", "yeniden") in rel and ("a2", "abc1234", "commit") in rel and ("actions", "a1", "claim") in rel
    html = bg.render(d)
    assert "__DATA__" not in html and "__TS__" not in html and "abc1234" in html


def test_render_live_ve_zoom_isaretleri():
    d = {"nodes": [], "edges": [], "ts": "t"}
    assert "const LIVE=false;" in bg.render(d)
    h = bg.render(d, live=True)
    assert "const LIVE=true;" in h and "__LIVE__" not in h and "wheel" in h and "data.json" in h
