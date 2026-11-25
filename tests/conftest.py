"""Test izolasyonu: testler GERÇEK skills/ dizinine skill YAZMASIN.

MethodRunner testleri (FakeClient) 'oto-*' skill kaydeder; izolasyon olmadan pytest her çalıştığında
gerçek skills/'e çöp ('echo 0/1/2') düşer ve prompt'lara sızardı. Okuma gerçek dizinden, yazma geçici dizine.
"""
import pytest


@pytest.fixture(autouse=True)
def _skill_yazma_izolasyonu(tmp_path_factory, monkeypatch):
    import agent.skillbook as S
    orig_save, orig_dir = S.save, S._dir
    hedef = tmp_path_factory.mktemp("skills_yazma")

    def guvenli_save(*a, **k):
        S._dir = lambda: hedef
        try:
            return orig_save(*a, **k)
        finally:
            S._dir = orig_dir

    monkeypatch.setattr(S, "save", guvenli_save)
    yield
