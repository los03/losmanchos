"""selfheal birim testleri: ağ-engeli devre kesici + başarı yolu.

selfheal kalıcı ağ engelinde SONSUZ denemeyi bırakıp dürüstçe durmalı
(1. engel → Tor/SOCKS ile aşmayı dene, 2. engel → ORTAM ENGELİ dur). Yanlış
davranış ya boşa LLM/komut yakar ya da gerçek çözümü atlar. (selfheal.py hakem
dosyası; bu dosya yalnız TEST, kodu değiştirmez.)"""
import pytest
import selfheal as SH


def test_is_net_block_tespiti():
    assert SH._is_net_block("Connection reset by peer") is True
    assert SH._is_net_block("No address associated with hostname") is True
    assert SH._is_net_block("normal çıktı, her şey yolunda") is False


@pytest.fixture
def patched(monkeypatch, tmp_path):
    monkeypatch.setattr(SH, "WD", str(tmp_path))
    monkeypatch.setattr(SH, "llm_safe", lambda msgs: "```python\nprint('dene')\n```")
    return monkeypatch


def test_devre_kesici_ikinci_ag_engelinde_durur(patched, monkeypatch):
    # her çalıştırma ağ engeli + ilerleme yok (new=[])
    monkeypatch.setattr(SH, "run", lambda code: (1, "", "Connection reset by peer", []))
    ok, msg = SH.solve("bir hedefe eriş", maxn=6)
    assert ok is False
    assert "ORTAM ENGELİ" in msg          # 2. engelde dürüstçe durdu


def test_basari_yolu_doner(patched, monkeypatch):
    monkeypatch.setattr(SH, "run", lambda code: (0, "SONUC: tamamlandı", "", ["f.py"]))
    monkeypatch.setattr(SH, "judge", lambda *a, **k: {"ok": True, "neden": ""})
    monkeypatch.setattr(SH, "review", lambda goal, new: [])
    ok, msg = SH.solve("kolay hedef", maxn=3)
    assert ok is True and "SONUC" in msg


def test_ag_disi_hata_devre_kesiciyi_tetiklemez(patched, monkeypatch):
    # ilerleme VAR (new dolu) -> net_block_streak sıfırlanır, 'ORTAM ENGELİ' dönmez
    calls = {"n": 0}
    def _run(code):
        calls["n"] += 1
        return (1, "", "ValueError: bir kod hatası", ["f.py"])   # ağ değil, kod hatası
    monkeypatch.setattr(SH, "run", _run)
    monkeypatch.setattr(SH, "judge", lambda *a, **k: {"ok": False, "neden": "kod hatası"})
    ok, msg = SH.solve("hedef", maxn=3)
    assert ok is False and "ORTAM ENGELİ" not in msg
    assert calls["n"] == 3                 # tüm denemeler tüketildi (erken durmadı)
