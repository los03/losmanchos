"""Canlı koşu bulgusu: geocode (Nominatim 403) başarısız olunca LLM İstanbul koordinatları
UYDURUP devam etti; kanıt kapısı semantik hatayı yakalamıyor. Çare prompt kuralı:
başarısız aramadan sonra değer UYDURULMAZ. Bu test kuralın her iki prompt'ta da kaldığını kilitler."""
from agent.method import MethodRunner, Observation, StepResult


def _runner():
    return MethodRunner(client=None, expertise={"domain": "yazilim", "steps": [{"action": "geocode"}, {"action": "haritala"}]},
                        task="Darica koordinatlarini bul")


def _capture(r, monkeypatch):
    seen = {}
    monkeypatch.setattr(r, "_ask", lambda p, *a, **k: seen.setdefault("p", p) and '{"kind":"none","why":"x"}')
    return seen


def test_ilk_adim_promptunda_uydurma_yasagi(monkeypatch):
    r = _runner(); seen = _capture(r, monkeypatch)
    r._initial_plan()
    assert "UYDURMA" in seen["p"] and "none" in seen["p"]


def test_sonraki_adim_promptunda_uydurma_yasagi(monkeypatch):
    r = _runner(); seen = _capture(r, monkeypatch)
    last = StepResult(step_idx=1, action="geocode Darica",
                      observation=Observation(kind="error", detail="HTTP:403 Forbidden"))
    r._next_action(last, 1)
    assert "UYDURMA YASAGI" in seen["p"]
