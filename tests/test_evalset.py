"""agent/evalset: her gorevin dogrulayicisi referans cozumle gecer, bos klasorle KALIR."""
import re

from agent import evalset


def test_idler_benzersiz_ve_prompt_tek_satir(tmp_path):
    ids = [t["id"] for t in evalset.TASKS]
    assert len(ids) == len(set(ids)) == 10
    for t in evalset.TASKS:
        assert "\n" not in evalset._prompt(t, str(tmp_path))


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
    iyi = evalset.run_all(runner=lambda p, d: (_by_prompt(p)["ref"](d), "")[1] or (True, ""))
    assert iyi["total"] == 10 and iyi["passed"] == 10 and iyi["score"] == 1.0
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
