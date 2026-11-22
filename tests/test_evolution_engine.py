"""Evrim motoru: fitness ölçümü, nesil kaydı, iyileşme kararı."""
import importlib
import pytest


@pytest.fixture
def eng(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    (tmp_path / "state").mkdir(); (tmp_path / "base").mkdir()
    import agent.evolution_engine as E
    importlib.reload(E)
    return E


def test_is_improvement_kurali(eng):
    assert eng.is_improvement({"score": 100}, {"score": 110, "tests_failed": 0})
    assert eng.is_improvement({"score": 100}, {"score": 100, "tests_failed": 0})  # eşit = kabul
    assert not eng.is_improvement({"score": 100}, {"score": 90, "tests_failed": 0})  # düştü
    assert not eng.is_improvement({"score": 100}, {"score": 200, "tests_failed": 1})  # test kırdı


def test_accept_generation_versiyon_yukseltir(eng):
    e1 = eng.accept_generation({"score": 100, "tests_passed": 50}, "ilk nesil")
    assert e1["generation"] == 1 and e1["version"] == "0.1.1"
    e2 = eng.accept_generation({"score": 120, "tests_passed": 55}, "ikinci")
    assert e2["generation"] == 2 and e2["version"] == "0.1.2"
    lin = eng.load_lineage()
    assert len(lin["history"]) == 2 and lin["version"] == "0.1.2"


def test_summary(eng):
    eng.accept_generation({"score": 100, "tests_passed": 50}, "x")
    s = eng.summary()
    assert "v0.1.1" in s and "nesil 1" in s


def test_measure_fitness_calisir(eng, tmp_path):
    # test içeren mini repo
    (tmp_path / "base" / "tests").mkdir(parents=True)
    (tmp_path / "base" / "tests" / "test_x.py").write_text("def test_ok():\n    assert True\n")
    f = eng.measure_fitness(tmp_path / "base")
    assert f["tests_passed"] >= 1 and f["tests_failed"] == 0 and f["score"] > 0
