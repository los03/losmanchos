"""replay birim testleri: görev tekrar kayıtları (task/plan/commands)."""
import pytest
from agent.replay import Replay


@pytest.fixture
def rp(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    return Replay()


def test_save_ve_list(rp):
    rp.save("görev 1", ["adım"], ["ls", "pwd"])
    lst = rp.list()
    assert len(lst) == 1 and lst[0]["task"] == "görev 1"
    assert lst[0]["id"] == 1 and lst[0]["commands"] == ["ls", "pwd"]


def test_bos_task_kaydedilmez(rp):
    rp.save("", ["x"], ["y"])
    assert rp.list() == []


def test_get_1_bazli(rp):
    rp.save("a", [], [])
    rp.save("b", [], [])
    assert rp.get(1)["task"] == "a" and rp.get(2)["task"] == "b"
    assert rp.get(0) is None and rp.get(3) is None   # sınır dışı


def test_50_cap(rp):
    for i in range(60):
        rp.save(f"g{i}", [], [])
    assert len(rp.list()) == 50
    assert rp.list()[-1]["task"] == "g59"


def test_kalici_ve_clear(rp, tmp_path):
    rp.save("kalıcı", [], ["c"])
    assert (tmp_path / "replay.json").exists()
    r2 = Replay()
    assert any(e["task"] == "kalıcı" for e in r2.list())
    r2.clear()
    assert r2.list() == []


def test_commands_50_kirpilir(rp):
    rp.save("çok komut", [], [f"c{i}" for i in range(80)])
    assert len(rp.list()[0]["commands"]) == 50
