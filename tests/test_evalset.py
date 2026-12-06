"""agent/evalset: her gorevin dogrulayicisi referans cozumle gecer, bos klasorle KALIR."""
import re

from agent import evalset


def test_idler_benzersiz_ve_prompt_tek_satir(tmp_path):
    ids = [t["id"] for t in evalset.TASKS]
    assert len(ids) == len(set(ids)) and len(ids) >= 16   # büyüyen set
    for t in evalset.TASKS:
        assert "\n" not in evalset._prompt(t, str(tmp_path))


def test_held_out_bolunmesi(tmp_path):
    vis = {t["id"] for t in evalset.visible_tasks()}
    held = {t["id"] for t in evalset.heldout_tasks()}
    assert held and vis and not (vis & held)              # ayrık kümeler
    assert vis | held == {t["id"] for t in evalset.TASKS}  # tümünü kapsar


def test_her_gorev_ref_ile_gecer_bos_ile_kalir(tmp_path):
    for t in evalset.TASKS:
        d = tmp_path / t["id"]
        d.mkdir()
        t["setup"](d)
        assert not t["check"](d), f"{t['id']}: bos durumda gecmemeli"
        t["ref"](d)
        assert t["check"](d), f"{t['id']}: referans cozum gecmeli"


def _by_prompt(prompt):
    gid = re.search(r"\[gorev:(\w+)\]", prompt).group(1)
    return next(t for t in evalset.TASKS if t["id"] == gid)


def test_run_all_sahte_runner_skor(tmp_path):
    n = len(evalset.TASKS)
    iyi = evalset.run_all(runner=lambda p, d: (_by_prompt(p)["ref"](d), "")[1] or (True, ""))
    assert iyi["total"] == n and iyi["passed"] == n and iyi["score"] == 1.0
    kotu = evalset.run_all(runner=lambda p, d: (True, ""))
    assert kotu["passed"] == 0 and kotu["score"] == 0.0


def test_runner_patlarsa_olcum_surer():
    def boom(p, d):
        raise RuntimeError("x")
    r = evalset.run_all(runner=boom, only={"yaz", "say"})
    assert r["total"] == 2 and r["passed"] == 0


def test_hata_gorevinde_testi_degistirerek_gecmek_yok(tmp_path):
    t = next(x for x in evalset.TASKS if x["id"] == "hata")
    t["setup"](tmp_path)
    (tmp_path / "test_bug.py").write_text("def test_x():\n    assert True\n", encoding="utf-8")
    assert not t["check"](tmp_path)


def test_save_load_sinirli(tmp_path):
    p = tmp_path / "eval.jsonl"
    for i in range(evalset.KEEP + 5):
        evalset.save({"ts": str(i), "passed": 1, "total": 1, "score": 1.0}, path=p)
    rows = evalset.load(path=p)
    assert len(rows) == evalset.KEEP and rows[-1]["ts"] == str(evalset.KEEP + 4)


def test_summary_held_out_ve_asiri_uydurma_acigi(tmp_path):
    # Görünür görevler GEÇER, saklı görevler KALIR -> overfit_gap büyük (reward-hacking işareti)
    p = tmp_path / "eval.jsonl"
    tmap = {t["id"]: True for t in evalset.visible_tasks()}
    tmap.update({t["id"]: False for t in evalset.heldout_tasks()})
    evalset.save({"ts": "t0", "gen": 1, "passed": len(evalset.visible_tasks()),
                  "total": len(evalset.TASKS), "score": 0.6, "tasks": tmap}, path=p)
    s = evalset.summary(path=str(p))
    assert s["held_total"] == len(evalset.heldout_tasks())
    assert s["held_score"] == 0.0 and s["visible_score"] == 1.0
    assert s["overfit_gap"] == 1.0            # görünür 1.0 − saklı 0.0
