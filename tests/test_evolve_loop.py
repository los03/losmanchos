"""Otonom nesil döngüsü: iyileşme takibi, stall-dur, test-kırılınca geri alma."""
import pytest


def _loop():
    from agent.loop import AgentLoop
    lp = AgentLoop.__new__(AgentLoop)
    lp.on_info = lambda s: None
    lp.on_success = lambda s: None
    lp.on_error = lambda s: None
    lp.stop_requested = False
    return lp


def test_stall_durdurur(monkeypatch):
    lp = _loop()
    import agent.evolution_engine as ee
    # fitness hep aynı -> iyileşme yok -> 2 nesilde dur
    monkeypatch.setattr(ee, "measure_fitness", lambda b=None: {"score": 100, "tests_passed": 50, "tests_failed": 0})
    monkeypatch.setattr(lp, "_run_evolution", lambda m: "ok")
    monkeypatch.setattr(lp, "_git_head", lambda: "abc")
    out = lp.evolve_generations(n=10, stall_stop=2, lean=False)
    assert "nesil denendi" in out  # 10 değil, stall'da durdu


def test_iyilesme_devam_eder(monkeypatch):
    lp = _loop()
    import agent.evolution_engine as ee
    scores = iter([100, 110, 110, 120, 130, 140, 150])  # artıyor
    state = {"cur": 100}
    def fit(b=None):
        return {"score": state["cur"], "tests_passed": 50, "tests_failed": 0}
    def evo(m):
        state["cur"] += 10   # her nesil iyileşir
    monkeypatch.setattr(ee, "measure_fitness", fit)
    monkeypatch.setattr(lp, "_run_evolution", evo)
    monkeypatch.setattr(lp, "_git_head", lambda: "h")
    out = lp.evolve_generations(n=3, stall_stop=2, lean=False)
    assert "fitness 100 → 130" in out or "→ 130" in out   # 3 nesil, +30


def test_test_kirilinca_geri_alinir(monkeypatch):
    lp = _loop()
    import agent.evolution_engine as ee
    reset = {"called": False}
    seq = iter([
        {"score": 100, "tests_passed": 50, "tests_failed": 0},  # start
        {"score": 100, "tests_passed": 50, "tests_failed": 0},  # gen1 base
        {"score": 60, "tests_passed": 30, "tests_failed": 5},   # gen1 after (KIRILDI)
        {"score": 100, "tests_passed": 50, "tests_failed": 0},  # final
    ])
    monkeypatch.setattr(ee, "measure_fitness", lambda b=None: next(seq))
    monkeypatch.setattr(lp, "_run_evolution", lambda m: "x")
    monkeypatch.setattr(lp, "_git_head", lambda: "safe-head")
    monkeypatch.setattr(lp, "_git_reset_hard", lambda ref: reset.__setitem__("called", True))
    lp.evolve_generations(n=1, stall_stop=5, lean=False)
    assert reset["called"] is True   # test kırıldı -> güvenle geri alındı


def test_zaman_butcesi_durdurur(monkeypatch):
    """time_budget aşılınca döngü durur (20 dk sorunu bir daha olmasın)."""
    lp = _loop()
    import agent.evolution_engine as ee
    import time as _t
    monkeypatch.setattr(ee, "measure_fitness", lambda b=None: {"score": 100, "tests_passed": 50, "tests_failed": 0})
    # her nesil 'uzun sürsün' gibi: zaman ileri sarılır
    calls = {"n": 0}
    base_time = [1000.0]
    monkeypatch.setattr(_t, "time", lambda: base_time[0])
    def evo(m):
        calls["n"] += 1; base_time[0] += 100   # her nesil 100s "sürer"
    monkeypatch.setattr(lp, "_run_evolution", evo)
    monkeypatch.setattr(lp, "_git_head", lambda: "h")
    lp.evolve_generations(n=10, time_budget_sec=150, stall_stop=99, lean=False)
    assert calls["n"] <= 2   # 150s bütçe -> ~1-2 nesil sonra durur, 10 değil


def test_yalin_iyilesme_nesil_kaydeder(tmp_path, monkeypatch):
    """Yalın modda fitness artınca accept_generation çağrılır (soyağacı↑)."""
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.evolution_engine as ee; importlib.reload(ee)
    lp = _loop()
    scores = iter([100, 100, 130, 130])   # start, base, after(↑), final
    monkeypatch.setattr(ee, "measure_fitness", lambda b=None: {"score": next(scores), "tests_passed": 50, "tests_failed": 0})
    monkeypatch.setattr(lp, "_lean_candidates", lambda: ["agent/x.py"])
    monkeypatch.setattr(lp, "_evolve_once_lean", lambda t: (True, "ok"))
    monkeypatch.setattr(lp, "_git_head", lambda: "h")
    lp.evolve_generations(n=1, lean=True, stall_stop=5)
    assert ee.load_lineage()["generation"] >= 1   # nesil kaydedildi
