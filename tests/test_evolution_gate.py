"""evolution_gate birim testleri: evrim onay kapısı (hakem dosyası).

Callback varsa onu kullanır; yoksa OTO-ONAY (kullanıcı onaysız evrim istedi,
güvenlik test+rollback üst katmanda). evolution_gate.py hakem dosyası; bu dosya
yalnız TEST."""
import pytest
from agent import evolution_gate as EG


@pytest.fixture(autouse=True)
def temiz(monkeypatch):
    monkeypatch.setattr(EG, "_approval_callback", None)   # her test izole
    yield


def test_callback_yoksa_oto_onay(capsys):
    assert EG.request_approval("a.py", "update", "diff", "sebep") is True


def test_callback_sonucunu_doner():
    EG.set_approval_callback(lambda f, a, d, r: False)
    assert EG.request_approval("a.py", "update", "d") is False
    EG.set_approval_callback(lambda f, a, d, r: True)
    assert EG.request_approval("a.py", "update", "d") is True


def test_callback_istisnasi_false():
    def patlar(f, a, d, r): raise RuntimeError("boom")
    EG.set_approval_callback(patlar)
    assert EG.request_approval("a.py", "update", "d") is False


def test_callback_cagirim_argumanlari():
    captured = {}
    EG.set_approval_callback(lambda f, a, d, r: captured.update(f=f, a=a, d=d, r=r) or True)
    EG.request_approval("x.py", "create", "DIFF", "neden")
    assert captured == {"f": "x.py", "a": "create", "d": "DIFF", "r": "neden"}
