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


def test_record_outcome_guvenilmez_isaretler(strat):
    strat.record("disk bilgisi topla", ["p"], ["df -h"], success=True)
    from agent import learned_router as LR
    # 2 başarısızlık -> güvenilmez -> find artık döndürmez
    LR.record_outcome("disk bilgisi topla", ok=False)
    assert LR.find_learned_solution("disk bilgisi topla") is not None   # 1 fail: hâlâ ok
    LR.record_outcome("disk bilgisi topla", ok=False)
    assert LR.find_learned_solution("disk bilgisi topla") is None       # 2 fail: elendi
    LR.record_outcome("disk bilgisi topla", ok=True)                    # başarı -> sıfırlanır
    assert LR.find_learned_solution("disk bilgisi topla") is not None


def test_mcp_gorevi_ogrenilen_katmana_girmez(monkeypatch):
    import agent.learned_router as lr
    import agent.strategy_memory as sm

    class _S:
        data = {"strategies": [{"task": "Hangi MCP sunucuları tanımlı mcp_listele", "commands": ["echo x"], "fails": 0}]}
    monkeypatch.setattr(sm, "get_strategy", lambda: _S())
    assert lr.find_learned_solution("Hangi MCP sunucuları tanımlı mcp_listele") is None
    assert lr.find_learned_solution("hangi dosyalar tanımlı") is None  # eşleşme yok, yine None


def test_output_looks_failed_net_imzalar():
    f = LR._output_looks_failed
    assert f("find: ‘tests’: No such file or directory\n0")
    assert f("bash: foo: command not found")
    assert f("cat: x: Permission denied")
    assert f("ok\nTraceback (most recent call last):\n  File ...")
    assert not f("202") and not f("") and not f(None)
    assert not f("No such file diye bir metin arıyorum")      # imza ': ... or directory' biçiminde değil
