"""agent/strategy_memory.py: kayıt, benzer görev bulma, prompt biçimi, kalıcılık."""
import agent.strategy_memory as SM
from config import CONFIG


def _mem(tmp_path, monkeypatch):
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path)
    return SM.StrategyMemory()


def test_basarisiz_veya_bos_kaydedilmez(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    m.record("görev uzun", [], ["ls"], success=False)
    m.record("", [], ["ls"], success=True)
    assert m.data["strategies"] == []


def test_ayni_gorev_uses_artar(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    m.record("nmap ile port tara", ["p"], ["nmap x"], True)
    m.record("nmap ile port tara", ["p"], ["nmap x"], True)
    assert len(m.data["strategies"]) == 1 and m.data["strategies"][0]["uses"] == 2


def test_kalicilik(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    m.record("subdomain taraması yap", [], ["subfinder -d x"], True)
    m2 = SM.StrategyMemory()
    assert m2.data["strategies"][0]["commands"] == ["subfinder -d x"]


def test_bozuk_dosya_bos_baslar(tmp_path, monkeypatch):
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path)
    (tmp_path / "strategies.json").write_text("{bozuk")
    assert SM.StrategyMemory().data == {"strategies": []}


def test_find_similar_en_az_iki_ortak_kelime(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    m.record("hedef sitede subdomain taraması yap", [], ["subfinder"], True)
    assert m.find_similar("subdomain taraması başlat")
    assert m.find_similar("subdomain bul") == []   # tek ortak kelime
    assert m.find_similar("") == []


def test_find_similar_sirali_ve_en_fazla_iki(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    for t in ["port tarama nmap hedef", "port tarama nmap", "port tarama hedef nmap derin"]:
        m.record(t, [], ["c"], True)
    hits = m.find_similar("nmap port tarama hedef derin")
    assert len(hits) == 2 and hits[0]["task"] == "port tarama hedef nmap derin"


def test_format_for_prompt(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    assert m.format_for_prompt("hiçbir şey") == ""
    m.record("subdomain taraması yap", [], ["subfinder -d x"], True)
    out = m.format_for_prompt("subdomain taraması başlat")
    assert "STRATEJILER" in out and "subfinder -d x" in out


def test_en_fazla_50_strateji(tmp_path, monkeypatch):
    m = _mem(tmp_path, monkeypatch)
    for i in range(60):
        m.record(f"gorev numara{i} benzersiz", [], ["c"], True)
    assert len(m.data["strategies"]) == 50
