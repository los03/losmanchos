"""session_search / session_recall (tools/session_tools.py)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tools.session_tools as ST  # noqa: E402


@pytest.fixture
def store(tmp_path, monkeypatch):
    import agent.obsstore as O
    s = O.ObsStore(str(tmp_path / "o.db"))
    monkeypatch.setattr(O, "_STORE", s)
    yield s
    s.close()


def test_bos_sorgu_hata(store):
    assert ST.session_search("  ").startswith("HATA")


def test_bulunamadi_mesaji(store):
    assert "bulunamadı" in ST.session_search("hiçbirşeyyok")


def test_ozet_satirlari_ve_recall_ipucu(store):
    a = store.record("bulgu", "nginx kurulum hatası 502", "upstream kapalıydı", target="srv1")
    store.record("karar", "redis yapılandırıldı", "port 6379")
    out = ST.session_search("nginx hatası")
    assert f"[{a}] bulgu (srv1): nginx kurulum hatası 502" in out
    assert "redis" not in out
    assert f"session_recall" in out and str(a) in out


def test_task_begin_yankisi_elenir(store):
    store.record("task_begin", "docker imajı derle", "")
    b = store.record("sonuc", "docker imajı derlendi", "ok")
    out = ST.session_search("docker imajı")
    assert "task_begin" not in out and f"[{b}]" in out


def test_limit_sinirlari(store):
    for i in range(30):
        store.record("not", f"deneme kaydı {i}", "")
    assert len(ST.session_search("deneme kaydı", limit=3).splitlines()) == 3 + 1   # +ipucu satırı
    assert len(ST.session_search("deneme kaydı", limit=999).splitlines()) <= 15 + 1
    assert len(ST.session_search("deneme kaydı", limit="abc").splitlines()) == 5 + 1


def test_recall_tam_detay_ve_siralama(store):
    a = store.record("bulgu", "ilk", "AYRINTI-A")
    b = store.record("bulgu", "ikinci", "AYRINTI-B")
    out = ST.session_recall(f"{b}, {a}")
    assert out.index("AYRINTI-A") < out.index("AYRINTI-B")
    assert f"#{a}" in out and f"#{b}" in out


def test_recall_bos_ve_gecersiz(store):
    assert ST.session_recall("") == "Kayıt bulunamadı."
    assert ST.session_recall("abc,-,99999") == "Kayıt bulunamadı."


def test_gizli_anahtar_ciktiya_sizmaz(store):
    tok = "ghp_" + "q" * 24
    a = store.record("not", "token notu " + tok, "detay " + tok)
    assert tok not in ST.session_search("token notu")
    r = ST.session_recall(str(a))
    assert tok not in r and "[gizli]" in r


def test_registryde_gorunur(tmp_path, monkeypatch):
    import tools.registry as tr
    monkeypatch.setattr(tr, "TOOLS_INDEX", tmp_path / "idx.json")
    names = {t["name"] for t in tr.ToolRegistry().list_tools()}
    assert {"session_search", "session_recall"} <= names
