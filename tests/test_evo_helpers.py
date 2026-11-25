"""_run_evolution yardımcıları (saf mantık kilidi)."""
import pytest

from agent.loop_evolution import compute_evo_max, wants_web_search


@pytest.mark.parametrize("msg", ["yeni bir özellik ekle lütfen", "kodu gelistir ve hizlandir",
                                 "add a new FEATURE to the parser"])
def test_web_aramasi_gerekir(msg):
    assert wants_web_search(msg) is True


@pytest.mark.parametrize("msg", ["", None, "ekle", "bugünün tarihi nedir ki acaba",
                                 "x" * 40])
def test_web_aramasi_gerekmez(msg):
    assert wants_web_search(msg) is False


def test_evo_max_uzunluga_gore_artar_ve_max_ile_sinirlanir():
    assert compute_evo_max(0, 10, 60) == 10
    assert compute_evo_max(100, 10, 60) == 20
    assert compute_evo_max(10_000, 10, 60) == 60


def test_evo_max_nesil_tavani():
    assert compute_evo_max(1000, 10, 60, cap=5) == 5
    assert compute_evo_max(0, 10, 60, cap=99) == 10
    assert compute_evo_max(0, 10, 60, cap=0) == 10


def test_evo_gather_alti_deger_dondurur(monkeypatch):
    """_evo_gather bağlam toplayıcısı: hata durumunda bile 6'lı döner, çökmez."""
    from agent.loop_evolution import EvolutionMixin
    import agent.web_search as ws
    monkeypatch.setattr(ws, "full_search", lambda q: "SONUC")

    class _L(EvolutionMixin):
        client = None

        def on_info(self, *a, **k):
            pass

    out = _L()._evo_gather("kısa")
    assert isinstance(out, tuple) and len(out) == 6
    assert out[4] == ""          # kısa istek: web araması yok
