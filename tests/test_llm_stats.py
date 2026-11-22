"""LLM-kullanım sayacı: LLM'siz çözülen görev oranı (vizyon metriği)."""
import importlib, pytest


@pytest.fixture
def lr(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.learned_router as LR
    importlib.reload(LR)
    return LR


def test_sayac_ve_ozet(lr):
    assert lr.stats_summary() == ""          # başta boş
    lr.record(llm_free=True)
    lr.record(llm_free=True)
    lr.record(llm_free=False)
    s = lr.stats_summary()
    assert "2/3" in s and "%66" in s
