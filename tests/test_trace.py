"""tools/trace birim testleri: son N komut hata günlüğü."""
import pytest
from tools.trace import Traceback


@pytest.fixture
def tr(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    return Traceback()


def test_add_ve_show(tr):
    tr.add("ls", "dosyalar", True)
    tr.add("cat yok", "No such file", False)
    out = tr.show()
    assert "✅" in out and "ls" in out
    assert "❌" in out and "cat yok" in out
    assert "No such file" in out        # hata çıktısı gösterilir


def test_bos(tr):
    assert "traceback boş" in tr.show()


def test_10_cap(tr):
    for i in range(15):
        tr.add(f"cmd{i}", "", True)
    assert len(tr.data) == 10
    assert tr.data[-1]["command"] == "cmd14"


def test_basari_cikti_gosterilmez(tr):
    tr.add("ok", "uzun çıktı buraya", True)
    out = tr.show()
    assert "ok" in out and "uzun çıktı" not in out   # başarıda çıktı satırı yok


def test_kalicilik(tr, tmp_path):
    tr.add("x", "y", True)
    from tools.trace import Traceback as TB
    t2 = TB()
    assert any(e["command"] == "x" for e in t2.data)
