"""Öğrenme-katmanı-önce: yüksek benzerlikte LLM'siz, zayıfta None."""
import importlib
import pytest
from agent import learned_router as LR


def test_match_score():
    assert LR.match_score("testphp sqli taraması yap", "testphp sqli taraması") > 0.6
    assert LR.match_score("tamamen farklı konu", "testphp sqli") < 0.3


@pytest.fixture
def strat(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    return SM.get_strategy()


def test_yuksek_benzerlik_cozum_dondurur(strat):
    strat.record("sistem disk bilgisi topla", ["plan"], ["df -h", "free -h"], success=True)
    sol = LR.find_learned_solution("sistem disk bilgisi topla bana")
    assert sol and "df -h" in sol["commands"] and sol["score"] >= 0.7


def test_zayif_benzerlik_none(strat):
    strat.record("sistem disk bilgisi topla", ["plan"], ["df -h"], success=True)
    assert LR.find_learned_solution("tamamen alakasız bir şey xyz") is None


def test_komutsuz_strateji_none(strat):
    strat.record("boş komut görevi", ["plan"], [], success=True)
    assert LR.find_learned_solution("boş komut görevi") is None
