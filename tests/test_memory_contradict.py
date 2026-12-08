"""İnanç revizyonu: takılı kalmış OLUMSUZ inanç, gerçek olumlu gözlemle geri alınır.
Açık (ExpeL / 2026 bellek anketi): 'X hiç çalışmaz' doğrulanmış ders güven=1.0'da
sonsuza dek takılır, hiç yeniden denenmez. contradict() bunu kırar; olumlu/doğrulanmış
inançlara dokunmaz. Kapı agent/memory.py yamasında bunu çalıştırır (test_<ad>.py)."""
import importlib
import pytest


@pytest.fixture
def mem(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "memory_file", tmp_path / "memory.json")
    import agent.memory as M
    importlib.reload(M)
    return M.Memory()


def test_olumlu_gozlem_olumsuz_inanci_zayiflatir(mem):
    mem.add_lesson("pip install çalışmıyor Termux'ta kesinlikle")  # validated, güven 1.0
    f0 = mem.data["semantic"][0]
    assert f0["validated"] is True and f0["confidence"] == 1.0
    n = mem.contradict("pip install requests başarıyla kuruldu Termux")
    assert n == 1
    f = mem.data["semantic"][0]
    assert f["validated"] is False           # artık kalıcı değil
    assert f["confidence"] < 1.0             # güven düştü
    assert f.get("contradictions", 0) == 1


def test_olumlu_inanca_dokunmaz(mem):
    mem.add_lesson("testphp SQLi /artists.php?artist= DOĞRULANDI")  # olumlu, çelişki değil
    before = dict(mem.data["semantic"][0])
    n = mem.contradict("testphp tekrar tarandı sonuç aynı")
    assert n == 0
    assert mem.data["semantic"][0]["validated"] == before["validated"]
    assert mem.data["semantic"][0]["confidence"] == before["confidence"]


def test_olumsuz_gozlem_celiski_sayilmaz(mem):
    mem.add_fact("host example.com erişilemiyor", confidence=0.6)
    # yeni gözlem de olumsuz → inanç pekişmemeli ama contradict de tetiklenmemeli
    n = mem.contradict("example.com yine erişilemiyor timeout")
    assert n == 0


def test_yeterince_celisince_tamamen_duser(mem):
    mem.add_fact("servis foo çalışmaz bozuk", confidence=1.0, validated=True)
    assert len(mem.data["semantic"]) == 1
    for _ in range(3):
        mem.contradict("servis foo çalıştı düzgün yanıt verdi")
    assert mem.data["semantic"] == [] or all(
        "çalışmaz" not in f["text"] for f in mem.data["semantic"]
    )


def test_add_fact_otomatik_celistirir(mem):
    """add_fact olumlu bir gözlem eklerken takılı olumsuz inancı otomatik zayıflatır."""
    mem.add_lesson("kütüphane bar import error hep broken")   # olumsuz, validated
    mem.add_fact("kütüphane bar import başarıyla çalıştı sorunsuz")  # olumlu gözlem
    neg = [f for f in mem.data["semantic"] if "broken" in f["text"]]
    assert neg and neg[0]["validated"] is False and neg[0]["confidence"] < 1.0


def test_ilgisiz_olumsuz_inanc_korunur(mem):
    mem.add_fact("ağ wifi bağlantısı kopuyor sürekli fail", confidence=0.8)
    mem.contradict("veritabanı sorgusu başarıyla tamamlandı hızlı")  # ortak kelime yok
    f = mem.data["semantic"][0]
    assert f["confidence"] == 0.8 and f.get("contradictions", 0) == 0
