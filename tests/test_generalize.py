"""Komut genelleme: öğrenilen çözüm yeni hedefe uyarlanır (birebir replay değil)."""
import importlib, pytest
from agent import learned_router as LR


def test_generalize_hedef_degistirir():
    out = LR.generalize(["nmap -sV testphp.com", "curl http://testphp.com/x"],
                        "testphp.com tara", "ornek.net tara")
    assert out == ["nmap -sV ornek.net", "curl http://ornek.net/x"]


def test_hedef_yoksa_ayni_kalir():
    assert LR.generalize(["df -h", "free -h"], "disk bak", "bellek bak") == ["df -h", "free -h"]


def test_find_learned_genellestirir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    SM.get_strategy().record("testphp.vulnweb.com port taraması yap",
                             ["plan"], ["nmap -sV testphp.vulnweb.com"], success=True)
    sol = LR.find_learned_solution("example.com port taraması yap")
    assert sol and sol["commands"] == ["nmap -sV example.com"] and sol["generalized"] is True
