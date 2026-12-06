"""Evrim geri-alma: her nesil git çıpasını (head) saklasın, tek tek geri dönülebilsin
(lider kendini geliştiren ürünlerin 'update history + rollback' özelliği — Prime Intellect
/ Ouroboros 2026). Plan YIKICI DEĞİL: history yeniden yazılmaz, force-push yok."""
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


def test_accept_generation_head_cipasi_saklar(eng, monkeypatch):
    monkeypatch.setattr(eng, "_git_head", lambda: "abc1234")
    e = eng.accept_generation({"score": 100, "tests_passed": 50}, "nesil")
    assert e["head"] == "abc1234"
    assert eng.load_lineage()["history"][-1]["head"] == "abc1234"


def test_accept_generation_head_anahtari_her_zaman_var(eng):
    # git yoksa bile 'head' anahtarı bulunmalı (boş string) — geriye uyum
    e = eng.accept_generation({"score": 100, "tests_passed": 50}, "nesil")
    assert "head" in e and isinstance(e["head"], str)


def test_find_generation(eng, monkeypatch):
    monkeypatch.setattr(eng, "_git_head", lambda: "h1")
    eng.accept_generation({"score": 100}, "a")
    monkeypatch.setattr(eng, "_git_head", lambda: "h2")
    eng.accept_generation({"score": 110}, "b")
    assert eng.find_generation(2)["head"] == "h2"
    assert eng.find_generation(99) == {}


def test_rollback_plan_yikici_degil(eng, monkeypatch):
    monkeypatch.setattr(eng, "_git_head", lambda: "deadbee")
    eng.accept_generation({"score": 100}, "hedef nesil")
    p = eng.rollback_plan(1)
    assert p["var"] and p["head"] == "deadbee" and p["gen"] == 1
    assert "revert" in p["revert_cmd"] and "deadbee" in p["revert_cmd"]
    assert "deadbee..HEAD" in p["inspect_cmd"]
    # history yeniden yazan komut (reset --hard / rebase / push -f) ASLA önerilmez
    for bad in ("reset --hard", "rebase", "push -f", "--force"):
        assert bad not in p["revert_cmd"] and bad not in p["inspect_cmd"]


def test_rollback_plan_head_yoksa_reddeder(eng):
    eng.accept_generation({"score": 100}, "head yok")   # git yok -> head=""
    p = eng.rollback_plan(1)
    assert not p["var"] and "head" in p["reason"]


def test_rollback_plan_olmayan_nesil(eng):
    p = eng.rollback_plan(42)
    assert not p["var"] and "42" in p["reason"]


def test_history_text_cipa_ve_ipucu_gosterir(eng, monkeypatch):
    monkeypatch.setattr(eng, "_git_head", lambda: "cafe123")
    eng.accept_generation({"score": 100, "tests_passed": 5}, "x")
    txt = eng.history_text()
    assert "cafe123" in txt and "rollback" in txt
