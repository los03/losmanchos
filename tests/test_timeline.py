"""timeline birim testleri: oturum olay günlüğü (/timeline panosu)."""
import pytest
from agent.timeline import Timeline


@pytest.fixture
def tl(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    return Timeline()


def test_add_ve_show(tl):
    tl.add("user", "merhaba")
    tl.add("cmd", "ls -la")
    out = tl.show()
    assert "merhaba" in out and "ls -la" in out
    assert "[U]" in out and "[C]" in out      # kind ikonları


def test_bos_timeline(tl):
    assert "timeline boş" in tl.show()


def test_200_cap(tl):
    for i in range(250):
        tl.add("ok", f"olay {i}")
    assert len(tl.events) == 200
    assert tl.events[-1]["text"] == "olay 249"   # en yeni korunur


def test_kalici_diske_yazar(tl, tmp_path):
    tl.add("done", "bitti")
    assert (tmp_path / "timeline.json").exists()
    t2 = Timeline()                              # aynı dosyadan yükler
    assert any(e["text"] == "bitti" for e in t2.events)


def test_clear(tl, tmp_path):
    tl.add("ok", "x")
    tl.clear()
    assert tl.events == [] and not (tmp_path / "timeline.json").exists()
