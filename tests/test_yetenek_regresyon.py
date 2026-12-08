"""Per-görev regresyon denetimi: önce GEÇEN bir yetenek şimdi BAŞARISIZ olunca, toplam
skor yükselse/eşit kalsa bile yakalanmalı (2026 self-improving coding agent araştırması:
reward-hacking / 'skor yüksek ama gerçek performans düştü' → toplam skor DIŞINDA bağımsız
denetim). Kapı agent/evalset.py yamasında bunu çalıştırır."""
import json

from agent import evalset


def _write(tmp_path, records):
    p = tmp_path / "eval.jsonl"
    rows = []
    for i, tasks in enumerate(records):
        n = len(tasks); passed = sum(1 for v in tasks.values() if v)
        rows.append({"ts": f"t{i}", "gen": i, "head": f"h{i}", "total": n, "passed": passed,
                     "score": round(passed / n, 3) if n else 0.0, "tasks": tasks, "notes": {}})
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return str(p)


def test_tek_kayit_regresyon_yok(tmp_path):
    p = _write(tmp_path, [{"a": True, "b": False}])
    assert evalset.regressions(path=p) == {"var": False, "flipped": [], "recovered": []}


def test_gecen_gorev_simdi_kaliyor_flipped(tmp_path):
    # a: geçti→kaldı (REGRESYON), b: kaldı→geçti (iyileşme), c: sabit
    p = _write(tmp_path, [{"a": True, "b": False, "c": True},
                          {"a": False, "b": True, "c": True}])
    r = evalset.regressions(path=p)
    assert r["flipped"] == ["a"] and r["recovered"] == ["b"]


def test_toplam_skor_esit_ama_regresyon_var(tmp_path):
    # İki görev yer değiştirdi: skor 0.5=0.5 (değişmedi) ama 'a' yeteneği gerile­di
    p = _write(tmp_path, [{"a": True, "b": False}, {"a": False, "b": True}])
    s = evalset.summary(path=p)
    assert s["delta"] == 0.0 and s["arrow"] == "→"      # toplam skor denetimi kaçırır
    assert s["regressions"] == ["a"] and s["reg_count"] == 1   # per-görev yakalar


def test_regresyon_yoksa_bos(tmp_path):
    p = _write(tmp_path, [{"a": True, "b": False}, {"a": True, "b": True}])
    s = evalset.summary(path=p)
    assert s["regressions"] == [] and s["reg_count"] == 0


def test_durum_regresyon_uyarisi(monkeypatch):
    from agent import durum
    monkeypatch.setattr("agent.evalset.summary",
                        lambda *a, **k: {"var": True, "score": 0.6, "passed": 3, "total": 5,
                                         "gen": 4, "arrow": "→", "n": 8, "regressions": ["x", "y"]})
    line = durum.cap_lines()[0]
    assert "REGRESYON" in line and "x" in line and "y" in line


def test_durum_regresyon_yoksa_uyari_yok(monkeypatch):
    from agent import durum
    monkeypatch.setattr("agent.evalset.summary",
                        lambda *a, **k: {"var": True, "score": 0.8, "passed": 4, "total": 5,
                                         "gen": 3, "arrow": "↑", "n": 7, "regressions": []})
    assert "REGRESYON" not in durum.cap_lines()[0]


def test_durum_asiri_uydurma_uyarisi(monkeypatch):
    from agent import durum
    monkeypatch.setattr("agent.evalset.summary",
                        lambda *a, **k: {"var": True, "score": 0.7, "passed": 7, "total": 10,
                                         "gen": 5, "arrow": "↑", "n": 9, "regressions": [],
                                         "held_total": 3, "held_score": 0.33, "overfit_gap": 0.6})
    assert "AŞIRI-UYDURMA" in durum.cap_lines()[0]
