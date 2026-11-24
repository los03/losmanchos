"""Evrim geçmişi: soyağacı trendi (↑/↓/=)."""
import importlib, pytest


@pytest.fixture
def E(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    (tmp_path).mkdir(exist_ok=True)
    import agent.evolution_engine as EE; importlib.reload(EE)
    return EE


def test_bos_gecmis(E):
    assert "Henüz evrim" in E.history_text()


def test_trend_oklari(E):
    E.accept_generation({"score": 100, "tests_passed": 50}, "a")
    E.accept_generation({"score": 120, "tests_passed": 55}, "b")
    E.accept_generation({"score": 110, "tests_passed": 52}, "c")
    out = E.history_text()
    assert "nesil 1" in out and "nesil 3" in out
    assert "↑" in out and "↓" in out    # 100→120 artış, 120→110 düşüş
