"""evolution_intent birim testleri: 'bu istek kod değişikliği mi?' sınıflandırması.

Dispatch bu karara göre EVOLUTION yoluna sapar (kendi kodunu düzenleme). Yanlış
sınıflandırma ya gereksiz evrim tetikler ya da gerçek evrim isteğini kaçırır.
Belirsiz/hata durumunda GÜVENLİ taraf = NO (False)."""
from agent import evolution_intent as EI


class FakeClient:
    def __init__(self, reply): self._reply = reply
    def complete(self, prompt, task_type="chat"):
        yield self._reply


def test_cok_kisa_false_llmsiz():
    # <5 karakter -> LLM'e gitmeden False
    assert EI.is_evolution_request("ab") is False
    assert EI.is_evolution_request("") is False


def test_evolution_yaniti_true():
    assert EI.is_evolution_request("kendini evrimleştir", FakeClient("EVOLUTION")) is True


def test_no_yaniti_false():
    assert EI.is_evolution_request("barış manço resmi göster", FakeClient("NO")) is False


def test_belirsiz_yanit_guvenli_false():
    assert EI.is_evolution_request("bir şey", FakeClient("BELKİ")) is False


def test_istisna_false():
    class Boom:
        def complete(self, prompt, task_type="chat"):
            raise RuntimeError("ağ yok")
            yield  # pragma: no cover
    assert EI.is_evolution_request("kendini geliştir", Boom()) is False


def test_client_none_olusturulamazsa_false(monkeypatch):
    # client=None -> DeepSeekClient yaratmayı dener; başarısızsa False
    import agent.client as C
    def boom(*a, **k): raise RuntimeError("client yok")
    monkeypatch.setattr(C, "DeepSeekClient", boom)
    assert EI.is_evolution_request("kendi kodunu refactor et") is False
