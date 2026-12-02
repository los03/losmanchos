"""ask_user birim testleri: takılınca kullanıcıya seçenekli soru/öneri üretimi.

method motoru bir adımı çözemeyince LLM'den SOMUT seçenekler ister; JSON bozuksa
veya LLM patlarsa güvenli varsayılan seçeneklere düşmeli (akış kilitlenmesin)."""
from agent import ask_user as AU
from agent.method import StepResult, Observation


def _unresolved():
    return [StepResult(0, "hedefe eriş", Observation("error_response", detail="403"),
                       resolved=False)]


class FakeClient:
    def __init__(self, reply): self._reply = reply
    def complete(self, prompt, task_type="chat"):
        yield self._reply


# ─── _parse_json: çok-yollu ayrıştırma ───

def test_parse_json_duz():
    assert AU._parse_json('{"a": 1}') == {"a": 1}


def test_parse_json_kod_blogu():
    assert AU._parse_json('```json\n{"a": 2}\n```') == {"a": 2}


def test_parse_json_gomulu():
    assert AU._parse_json('bla bla {"a": 3} son') == {"a": 3}


def test_parse_json_bozuk_none():
    assert AU._parse_json("hiç json yok") is None
    assert AU._parse_json("") is None


# ─── _default_options ───

def test_default_options_yapisi():
    d = AU._default_options()
    assert len(d) == 1 and d[0]["options"]
    assert all({"n", "label", "hint"} <= set(o) for o in d[0]["options"])


# ─── _ask_llm_options ───

def test_llm_options_gecerli_json():
    reply = ('{"question": "ne yapalım?", "options": ['
             '{"n": 1, "label": "farklı UA dene", "hint": "otomatik"},'
             '{"n": 2, "label": "bitir", "hint": "raporla"}]}')
    out = AU._ask_llm_options(FakeClient(reply), "durum", _unresolved())
    assert out[0]["question"] == "ne yapalım?"
    labels = [o["label"] for o in out[0]["options"]]
    assert "farklı UA dene" in labels and len(out[0]["options"]) == 2


def test_llm_options_bozuk_json_varsayilana_duser():
    out = AU._ask_llm_options(FakeClient("saçma yanıt"), "durum", _unresolved())
    assert out == AU._default_options()


def test_llm_options_istisna_varsayilana_duser():
    class Boom:
        def complete(self, prompt, task_type="chat"):
            raise RuntimeError("ağ")
            yield  # pragma: no cover
    out = AU._ask_llm_options(Boom(), "durum", _unresolved())
    assert out == AU._default_options()


def test_llm_options_etiketsiz_secenek_elenir():
    reply = ('{"question": "q", "options": ['
             '{"n": 1, "label": "", "hint": "boş etiket"},'
             '{"n": 2, "label": "geçerli", "hint": "x"}]}')
    out = AU._ask_llm_options(FakeClient(reply), "d", _unresolved())
    labels = [o["label"] for o in out[0]["options"]]
    assert labels == ["geçerli"]        # boş etiketli elendi


def test_propose_options_spec_doner():
    reply = '{"question": "q2", "options": [{"n": 1, "label": "dene", "hint": "h"}]}'
    spec = AU.propose_options(FakeClient(reply), "durum", _unresolved())
    assert spec["question"] == "q2" and spec["options"][0]["label"] == "dene"
