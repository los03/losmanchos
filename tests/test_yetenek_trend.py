"""Yetenek benchmark görünürlüğü (başkalarının self-improving ajanlarından: sia/OpenTracy
benchmark'ı merkeze koyar). losmanchos eval.jsonl'i zaten tutuyordu ama skor/trend
hiçbir yerde görünmüyordu — summary() + durum + beyin çipi."""
import json

from agent import evalset


def _write(tmp_path, scores):
    p = tmp_path / "eval.jsonl"
    rows = [{"ts": f"t{i}", "gen": i, "head": f"h{i}", "total": 5,
             "passed": int(round(s * 5)), "score": s, "tasks": {}, "notes": {}}
            for i, s in enumerate(scores)]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return p


def test_summary_bos(tmp_path):
    assert evalset.summary(path=str(tmp_path / "yok.jsonl")) == {"var": False}


def test_summary_yukselen_trend(tmp_path):
    p = _write(tmp_path, [0.4, 0.6, 0.8])
    s = evalset.summary(path=str(p))
    assert s["var"] and s["score"] == 0.8 and s["gen"] == 2
    assert s["delta"] == 0.2 and s["arrow"] == "↑"
    assert s["history"] == [0.4, 0.6, 0.8] and s["n"] == 3


def test_summary_dusen_ve_sabit(tmp_path):
    assert evalset.summary(path=str(_write(tmp_path, [0.8, 0.6])))["arrow"] == "↓"
    assert evalset.summary(path=str(_write(tmp_path, [0.6, 0.6])))["arrow"] == "→"


def test_durum_yetenek_satiri(monkeypatch):
    from agent import durum
    monkeypatch.setattr("agent.evalset.summary",
                        lambda *a, **k: {"var": True, "score": 0.8, "passed": 4, "total": 5,
                                         "gen": 3, "arrow": "↑", "n": 7})
    lines = durum.cap_lines()
    assert lines and "yetenek:" in lines[0] and "4/5" in lines[0] and "↑" in lines[0]


def test_durum_yetenek_kayit_yoksa(monkeypatch):
    from agent import durum
    monkeypatch.setattr("agent.evalset.summary", lambda *a, **k: {"var": False})
    assert "kayıt yok" in durum.cap_lines()[0]


def test_beyin_yetenek_summary_yansitir(monkeypatch):
    from tools import beyin_graph as B
    monkeypatch.setattr("agent.evalset.summary", lambda *a, **k: {"var": True, "score": 0.9})
    assert B._yetenek() == {"var": True, "score": 0.9}


def test_beyin_build_sozlugunde_yetenek_var():
    import pathlib
    src = pathlib.Path("tools/beyin_graph.py").read_text(encoding="utf-8")
    assert '"yetenek": _yetenek()' in src        # /data.json beyin sayfasına taşır
