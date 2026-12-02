"""agent/replay.py (kalıcı kayıt) ve agent/file_map.py (AST haritası + arama)."""
import importlib
import pytest


@pytest.fixture
def replay(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.replay as R
    importlib.reload(R)
    return R


def test_replay_kaydet_getir_ve_kalicilik(replay):
    r = replay.Replay()
    r.save("tara", ["recon"], ["nmap x"])
    assert r.get(1)["task"] == "tara" and r.get(1)["commands"] == ["nmap x"]
    assert replay.Replay().get(1)["plan"] == ["recon"]       # diskten geri yüklenir


def test_replay_bos_gorev_kaydedilmez_ve_sinirlar(replay):
    r = replay.Replay()
    r.save("", ["p"], ["c"])
    assert r.list() == []
    assert r.get(0) is None and r.get(1) is None and r.get(-1) is None
    r.save("t" * 500, [], ["c"] * 80)
    assert len(r.get(1)["task"]) == 200 and len(r.get(1)["commands"]) == 50


def test_replay_son_50_ve_clear(replay):
    r = replay.Replay()
    for i in range(55):
        r.save(f"g{i}", [], [])
    assert len(r.list()) == 50 and r.get(1)["task"] == "g5"
    r.clear()
    assert r.list() == [] and replay.Replay().list() == []


def test_replay_bozuk_dosya_bos_baslar(replay, tmp_path):
    (tmp_path / "replay.json").write_text("{bozuk")
    assert replay.Replay().list() == []


SRC = '''import os
from json import dumps

class A:
    def m(self):
        return 1

def f():
    return os.getcwd()
'''


def test_file_map_yapiyi_cikarir(tmp_path):
    from agent.file_map import file_map
    p = tmp_path / "mod.py"
    p.write_text(SRC)
    out = file_map(str(p))
    assert "HARITA: mod.py" in out
    assert "import os" in out and "from json import dumps" in out
    assert "A  (satir 4-6" in out and "A.m  (satir 5-6" in out and "f  (satir 8-9" in out


def test_file_map_hata_yollari_ve_limit(tmp_path):
    from agent.file_map import file_map
    assert file_map(str(tmp_path / "yok.py")).startswith("dosya yok")
    bozuk = tmp_path / "b.py"
    bozuk.write_text("def (:\n")
    assert file_map(str(bozuk)).startswith("syntax hatasi")
    many = tmp_path / "m.py"
    many.write_text("\n".join(f"def f{i}(): pass" for i in range(10)))
    assert "... 7 fonksiyon daha" in file_map(str(many), max_functions=3)


def test_find_in_file(tmp_path):
    from agent.file_map import find_in_file
    p = tmp_path / "a.txt"
    p.write_text("bir\niki aranan\nüç\naranan son")
    out = find_in_file(str(p), "aranan")
    assert "2 sonuc" in out and "   2| iki aranan" in out and "   4| aranan son" in out
    assert find_in_file(str(p), "yokkk") == "'yokkk' bulunamadi"
    assert find_in_file(str(tmp_path / "x"), "a").startswith("dosya yok")
