"""heartbeat birim testleri: guard.py takılma bekçisi buna dayanır.

Yanlış yazım -> ya hang hiç yakalanmaz (süreç sonsuza takılı kalır) ya da sağlıklı
süreç boşuna öldürülür. Sözleşme: busy/idle/pulse durumu atomik yazar, LOS_HEARTBEAT
yoksa sessizdir, _MIN_GAP gereksiz yazımı kısar. Evrim kapısı için test_<modul>.py."""
import json
import pytest
from agent import heartbeat as HB


@pytest.fixture
def hb(tmp_path, monkeypatch):
    f = tmp_path / "hb.json"
    monkeypatch.setattr(HB, "HB_PATH", str(f))
    # modül-global son durum önbelleğini tazele (testler birbirini etkilemesin)
    monkeypatch.setattr(HB, "_last", {"state": None, "where": "", "t": 0.0})
    return f


def test_hb_yoksa_sessiz(monkeypatch, tmp_path):
    # LOS_HEARTBEAT boş -> hiçbir şey yazma, çökme yok
    monkeypatch.setattr(HB, "HB_PATH", "")
    monkeypatch.setattr(HB, "_last", {"state": None, "where": "", "t": 0.0})
    HB.busy("x"); HB.idle(); HB.pulse()
    assert not (tmp_path / "hb.json").exists()


def test_busy_durumu_yazar(hb):
    HB.busy("tarama")
    d = HB.read(str(hb))
    assert d and d["state"] == "busy" and d["where"] == "tarama"
    assert isinstance(d["pid"], int) and d["ts"] > 0


def test_idle_durumu_yazar(hb):
    HB.busy("iş")
    HB.idle("input")
    d = HB.read(str(hb))
    assert d["state"] == "idle" and d["where"] == "input"


def test_min_gap_ayni_durumu_kismar(hb):
    HB.busy("aynı")
    ts1 = HB.read(str(hb))["ts"]
    HB.busy("aynı")                 # aynı state+where, <2sn -> yeniden yazmaz
    assert HB.read(str(hb))["ts"] == ts1


def test_farkli_where_yeniden_yazar(hb):
    HB.busy("ilk")
    ts1 = HB.read(str(hb))["ts"]
    HB.busy("ikinci")               # where değişti -> yazar
    d = HB.read(str(hb))
    assert d["where"] == "ikinci" and d["ts"] >= ts1


def test_pulse_sadece_busy_iken_yazar(hb):
    HB.idle("input")
    before = HB.read(str(hb))["ts"]
    HB.pulse()                      # son durum idle -> pulse hiçbir şey yapmaz
    assert HB.read(str(hb))["ts"] == before
    # busy iken pulse ilerlemeyi tazeler
    HB.busy("uzun iş")
    HB.pulse()
    assert HB.read(str(hb))["state"] == "busy"


def test_working_context_busy_sonra_idle(hb):
    with HB.working("blok"):
        d = HB.read(str(hb))
        assert d["state"] == "busy" and d["where"] == "blok"
    # çıkışta idle
    assert HB.read(str(hb))["state"] == "idle"


def test_read_bozuk_veya_yok_none(tmp_path):
    assert HB.read(str(tmp_path / "yok.json")) is None
    bad = tmp_path / "bozuk.json"
    bad.write_text("{bozuk json", encoding="utf-8")
    assert HB.read(str(bad)) is None


def test_yazilan_dosya_gecerli_json(hb):
    HB.busy("kontrol")
    # guard tarafı ham json.load edebilmeli
    raw = hb.read_text(encoding="utf-8")
    obj = json.loads(raw)
    assert set(obj) >= {"pid", "state", "where", "ts"}
