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
    (tmp_path / "base" / "tests" / "test_x.py").write_text("def test_ok():\n    assert len(\"ab\") == 2\n")
    f = eng.measure_fitness(tmp_path / "base")
    assert f["tests_passed"] >= 1 and f["tests_failed"] == 0 and f["score"] > 0


def _mk(tmp_path, tests: dict, modules: dict = None):
    base = tmp_path / "base"
    (base / "tests").mkdir(parents=True, exist_ok=True)
    for name, src in tests.items():
        (base / "tests" / name).write_text(src)
    for name, src in (modules or {}).items():
        (base / "agent").mkdir(exist_ok=True)
        (base / "agent" / name).write_text(src)
    return base


def test_anlamsiz_testler_skora_sayilmaz(eng, tmp_path):
    base = _mk(tmp_path, {"test_a.py": (
        "def test_1():\n    assert True\n"
        "def test_2():\n    assert 1 == 1\n"
        "def test_3():\n    pass\n"
        "def test_4():\n    x = 1\n    assert x == 1\n")})
    ta = eng.analyze_tests(base)
    assert ta["meaningful"] == 1 and ta["trivial"] == 3
    f = eng.measure_fitness(base)
    assert f["tests_passed"] == 4 and f["effective_tests"] == 1 and f["trivial_tests"] == 3


def test_anlamsiz_test_eklemek_fitness_artirmaz(eng, tmp_path):
    real = "def test_r():\n    v = [1]\n    assert len(v) == 1\n"
    base = _mk(tmp_path, {"test_a.py": real})
    before = eng.measure_fitness(base)
    (base / "tests" / "test_a.py").write_text(real + "".join(
        f"def test_f{i}():\n    assert True\n" for i in range(20)))
    after = eng.measure_fitness(base)
    assert after["score"] == before["score"]


def test_raises_ve_assertx_anlamli(eng, tmp_path):
    base = _mk(tmp_path, {"test_a.py": (
        "import pytest\n"
        "def test_r():\n    with pytest.raises(ValueError):\n        int('x')\n"
        "class T:\n    def test_m(self):\n        self.assertEqual(1, 1)\n")})
    ta = eng.analyze_tests(base)
    assert ta["meaningful"] == 2 and ta["trivial"] == 0


def test_saplama_modul_bonus_vermez(eng, tmp_path):
    real = "\n".join(f"def f{i}():\n    return {i}" for i in range(6))
    base = _mk(tmp_path, {}, {"real.py": real, "stub.py": "# bos\nx = 1\n", "__init__.py": ""})
    assert eng._real_modules(base) == ["real"]


def test_cesitlilik_testli_modul_bonus(eng, tmp_path):
    real = "\n".join(f"def f{i}():\n    return {i}" for i in range(6))
    t = "def test_x():\n    v = [1]\n    assert len(v) == 1\n"
    a = _mk(tmp_path / "a", {"test_one.py": t}, {"one.py": real, "two.py": real})
    f = eng.measure_fitness(a)
    assert f["covered_modules"] == 1 and f["modules"] == 2
    # testsiz modüle de test eklemek, aynı modüle ikinci test eklemekten daha çok kazandırır
    (a / "tests" / "test_one.py").write_text(t + "def test_y():\n    v = [2]\n    assert len(v) == 1\n")
    same_mod = eng.measure_fitness(a)
    (a / "tests" / "test_one.py").write_text(t)
    (a / "tests" / "test_two.py").write_text(t)
    new_mod = eng.measure_fitness(a)
    assert new_mod["score"] > f["score"] and new_mod["covered_modules"] == 2
    assert new_mod["score"] - f["score"] == same_mod["score"] - f["score"] + 3


def test_bozuk_test_dosyasi_atlanir(eng, tmp_path):
    base = _mk(tmp_path, {"test_bad.py": "def (:\n"})
    assert eng.analyze_tests(base)["meaningful"] == 0
