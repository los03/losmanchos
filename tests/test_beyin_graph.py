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
