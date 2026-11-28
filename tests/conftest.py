"""Test izolasyonu: testler GERÇEK skills/ dizinine skill YAZMASIN.

MethodRunner testleri (FakeClient) 'oto-*' skill kaydeder; izolasyon olmadan pytest her çalıştığında
gerçek skills/'e çöp ('echo 0/1/2') düşer ve prompt'lara sızardı. Okuma gerçek dizinden, yazma geçici dizine.
"""
import pytest


@pytest.fixture(autouse=True)
def _skill_yazma_izolasyonu(tmp_path_factory, monkeypatch):
    import agent.skillbook as S
    orig_dir = S._dir
    hedef = tmp_path_factory.mktemp("skills_yazma")

    def sar(orig):
        def guvenli(*a, **k):
            S._dir = lambda: hedef
            try:
                return orig(*a, **k)
            finally:
                S._dir = orig_dir
        return guvenli

    # skills/'e YAZAN tüm giriş noktaları geçici dizine yönlenir (save + H7 create/patch/delete)
    for fn in ("save", "create", "patch", "delete"):
        monkeypatch.setattr(S, fn, sar(getattr(S, fn)))
    yield


@pytest.fixture(autouse=True)
def _kopru_kapali(monkeypatch):
    """Claude git köprüsü testlerde varsayılan KAPALI (gerçek git/ağ'a gitmesin). Açan test delenv eder."""
    monkeypatch.setenv("LOS_FALLBACK_BRIDGE", "0")
