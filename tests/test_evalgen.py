"""evalgen: üretilen görevler ref ile geçer, boşla kalır, seed'e göre DEĞİŞİR (ezber imkânsız)."""
from agent import evalgen


def test_ref_gecer_bos_kalir(tmp_path):
    for seed in (1, 2, 3, 7, 42):
        for t in evalgen.generated_tasks(seed):
            d = tmp_path / f"{seed}_{t['id']}"
            d.mkdir()
            t["setup"](d)
            assert not t["check"](d), (seed, t["id"], "bos klasor gecmemeli")
            t["ref"](d)
            assert t["check"](d), (seed, t["id"], "ref gecmeli")


def test_ayni_seed_ayni_farkli_seed_farkli():
    a = {t["id"]: t["prompt"] for t in evalgen.generated_tasks(5)}
    assert a == {t["id"]: t["prompt"] for t in evalgen.generated_tasks(5)}
    degisen = 0
    for s in range(6, 16):
        b = {t["id"]: t["prompt"] for t in evalgen.generated_tasks(s)}
        degisen += sum(1 for k in a if a[k] != b.get(k))
    assert degisen > 10                                   # prompt parametreleri seed ile değişir


def test_cevap_veriden_hesaplanir_sabit_degil(tmp_path):
    vals = set()
    for s in range(1, 12):
        t = evalgen.generated_tasks(s, {"g_sayi"})[0]
        d = tmp_path / f"s{s}"
        d.mkdir()
        t["setup"](d)
        t["ref"](d)
        vals.add((d / "sonuc.txt").read_text())
    assert len(vals) > 3


def test_genis_alan_ve_tek_satir(tmp_path):
    ts = evalgen.generated_tasks(1)
    assert len({t["id"] for t in ts}) >= 10                # çok alanlı
    for t in ts:
        assert "\n" not in evalgen.E._prompt(t, str(tmp_path))


def test_evrim_kapisi_genel_skor_asiri_uyumu_reddeder():
    from agent.evolution_engine import is_improvement
    b = {"score": 0.8, "tests_failed": 0, "genel_score": 0.9}
    assert not is_improvement(b, {"score": 0.95, "tests_failed": 0, "genel_score": 0.6})   # sabit↑ genel↓ = aşırı uyum
    assert is_improvement(b, {"score": 0.85, "tests_failed": 0, "genel_score": 0.85})      # tolerans içi
    assert is_improvement({"score": 0.8}, {"score": 0.8, "tests_failed": 0})               # ölçüm yok: eski davranış


def test_eval_yml_genel_kosu_var():
    import pathlib
    y = pathlib.Path(".github/workflows/eval.yml").read_text(encoding="utf-8")
    assert "agent.evalgen run" in y and "eval_genel.jsonl" in y
