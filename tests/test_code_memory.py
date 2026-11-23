"""code_memory birim testleri: kod evrim hafızası (başarılı patch/desen/başarısızlık).

Evrim yolu geçmiş patch'leri ve öğrenilen desenleri buradan hatırlar; yanlış
kayıt/okuma evrimi yanlış yönlendirir. Kalıcılık (JSON), başarı/başarısızlık
ayrımı, desen eşleştirme, özet kapsanır."""
import pytest
from agent.code_memory import CodeMemory


@pytest.fixture
def mem(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "evolution_memory_file", tmp_path / "cm.json")
    return CodeMemory()


def test_basarili_patch_patches_e_basarisiz_failures_a(mem):
    mem.record_patch("a.py", "update", "neden1", "diff", tested_ok=True)
    mem.record_patch("b.py", "update", "neden2", "diff", tested_ok=False)
    assert len(mem.data["patches"]) == 1 and mem.data["patches"][0]["file"] == "a.py"
    assert len(mem.data["failures"]) == 1 and mem.data["failures"][0]["file"] == "b.py"


def test_kalici_json(mem, tmp_path, monkeypatch):
    mem.record_patch("x.py", "create", "kalıcılık testi", "d", tested_ok=True)
    # yeni örnek aynı dosyadan yükler
    import config
    m2 = CodeMemory()
    assert any(p["file"] == "x.py" for p in m2.data["patches"])


def test_find_similar_eslesir_ve_uses_artar(mem):
    mem.record_pattern("termux renk teması sorunu", "colors.properties yaz", "theme.py")
    hit = mem.find_similar("termux teması nasıl ayarlanır")   # 'termux'/'teması' ortak
    assert hit is not None and hit["uses"] == 2               # bulundu + uses++


def test_find_similar_eslesmezse_none(mem):
    mem.record_pattern("ağ bağlantısı kopması", "wait_online", "net.py")
    assert mem.find_similar("tamamen alakasız xyz konu") is None


def test_summary_bolumleri(mem):
    mem.record_patch("a.py", "update", "bir düzeltme", "d", tested_ok=True)
    mem.record_pattern("problem tanımı", "çözüm yolu", "e.py")
    mem.record_patch("c.py", "update", "kırık deneme", "d", tested_ok=False)
    s = mem.summary()
    assert "SON KOD DEĞİŞİKLİKLERİN" in s and "a.py" in s
    assert "ÖĞRENDİĞİN DESENLER" in s
    assert "BAŞARISIZ DENEMELER" in s and "c.py" in s


def test_bos_memory_bos_summary(mem):
    assert mem.summary() == ""


def test_bozuk_json_varsayilana_doner(tmp_path, monkeypatch):
    import config
    f = tmp_path / "bozuk.json"
    f.write_text("{bozuk", encoding="utf-8")
    monkeypatch.setattr(config.CONFIG, "evolution_memory_file", f)
    m = CodeMemory()
    assert m.data == {"patches": [], "patterns": [], "failures": [], "refactors": []}
