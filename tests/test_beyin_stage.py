"""tools/beyin_events.stage: adım olayları, tur sayacı, gizlilik (önizleme yalnız LOS_BEYIN_SHOW=1)."""
import importlib

import pytest


@pytest.fixture
def ev(tmp_path, monkeypatch):
    from tools import beyin_events
    importlib.reload(beyin_events)
    monkeypatch.setattr(beyin_events, "path", lambda: tmp_path / "beyin_events.jsonl")
    monkeypatch.delenv("LOS_BEYIN", raising=False)
    monkeypatch.delenv("LOS_BEYIN_SHOW", raising=False)
    return beyin_events


def test_adimlar_ve_tur_sayaci(ev):
    ev.stage("mesaj", "yeni mesaj")
    ev.stage("niyet", "sınıflandı", intent="CHAT")
    ev.stage("llm", "soruluyor")
    ev.stage("cevap", "hazır")
    ev.stage("mesaj", "ikinci")
    r = [e for e in ev.read(50) if e["kind"] == "stage"]
    assert [e["step"] for e in r] == ["mesaj", "niyet", "llm", "cevap", "mesaj"]
    assert [e["turn"] for e in r] == [1, 1, 1, 1, 2]
    assert r[1]["intent"] == "CHAT" and r[0]["why"] == "yeni mesaj"


def test_gecersiz_adim_yazilmaz(ev):
    ev.stage("bilinmeyen", "x")
    assert ev.read(10) == []


def test_onizleme_varsayilan_kapali(ev):
    ev.stage("mesaj", "m", preview="merhaba dünya")
    assert "preview" not in ev.read(5)[-1]


def test_onizleme_show_ile_acik(ev, monkeypatch):
    monkeypatch.setenv("LOS_BEYIN_SHOW", "1")
    ev.stage("mesaj", "m", preview="merhaba   dünya " + "x" * 200)
    p = ev.read(5)[-1]["preview"]
    assert p.startswith("merhaba dünya") and len(p) <= 80


def test_kapaliyken_yazmaz(ev, monkeypatch):
    monkeypatch.setenv("LOS_BEYIN", "0")
    ev.stage("mesaj", "m")
    assert ev.read(5) == []


def test_zaman_damgasi_ve_out(ev):
    ev.stage("cevap", "hazır", out="kod")
    e = ev.read(5)[-1]
    assert e["out"] == "kod" and isinstance(e["t"], float)


def test_usage_stage_say(tmp_path, monkeypatch):
    from tools import beyin_events, beyin_graph
    monkeypatch.setattr(beyin_events, "path", lambda: tmp_path / "e.jsonl")
    monkeypatch.delenv("LOS_BEYIN", raising=False)
    beyin_events.stage("mesaj", "a")
    beyin_events.stage("niyet", "b")
    beyin_events.stage("niyet", "c")
    u = beyin_graph._usage()
    assert u.get("agent.intent", 0) >= 2 and u.get("agent.loop", 0) >= 1
