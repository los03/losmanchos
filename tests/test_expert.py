"""agent/expert.py saf mantık — JSON çıkarma, fallback, format. Ağ/LLM yok."""
from agent.expert import _extract_json, _fallback, format_expertise, get_expertise


def test_extract_json_bicimleri():
    assert _extract_json('{"domain":"x"}') == {"domain": "x"}
    assert _extract_json('```json\n{"a":1}\n```') == {"a": 1}
    assert _extract_json('bla bla {"b":2} son') == {"b": 2}
    assert _extract_json("hiç json yok") is None
    assert _extract_json("") is None


def test_fallback_yapisi():
    fb = _fallback("sebep")
    assert fb["domain"] == "genel" and len(fb["steps"]) >= 2
    assert all("action" in s for s in fb["steps"])


def test_format_expertise():
    exp = {"domain": "security", "steps": [
        {"action": "nmap tara", "observe": "açık portlar", "done_when": "portlar listelendi"},
    ], "tools": ["nmap"], "success_criteria": "portlar bulundu", "pitfalls": ["rate limit"]}
    out = format_expertise(exp)
    assert "SECURITY" in out and "nmap tara" in out
    assert "ARACLAR: nmap" in out and "BASARI KRITERI" in out and "rate limit" in out


def test_get_expertise_llm_bos_fallback():
    class Empty:
        def complete(self, *a, **k):
            yield ""
    exp = get_expertise("bir görev", Empty())
    assert exp["domain"] == "genel"   # LLM boş -> fallback
