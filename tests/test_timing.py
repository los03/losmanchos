"""timing birim testleri: hedef probe → LLM timeout stratejisi (bug-bounty pacing).

llm_decide_timing LLM yanıtını TimingPlan'a çevirir; agent yoksa/patlarsa/boşsa
güvenli varsayılana döner."""
from agent import timing as T


class FakeLoop:
    def __init__(self, reply): self._reply = reply
    def _ask(self, prompt, task_type="chat"): return self._reply


def test_agent_yoksa_varsayilan():
    p = T.llm_decide_timing({}, None)
    assert isinstance(p, T.TimingPlan) and p.strategy == "normal"


def test_istisna_varsayilan():
    class Boom:
        def _ask(self, prompt, task_type="chat"): raise RuntimeError("ağ")
    assert T.llm_decide_timing({}, Boom()).strategy == "normal"


def test_bos_yanit_varsayilan():
    assert T.llm_decide_timing({}, FakeLoop("")).strategy == "normal"


def test_gecerli_plan_ayristirilir():
    reply = "TIMEOUT: 8\nRETRY: 2\nSTRATEGY: sabirli\nREASON: orta hızlı hedef"
    p = T.llm_decide_timing({"tcp_ms": 800}, FakeLoop(reply))
    assert p.read_timeout == 8.0 and p.retry == 2 and p.strategy == "sabirli"
    assert p.connect_timeout == 4.0           # read/2
    assert p.total_budget == 32.0             # 8 * 2 * 2


def test_format_plan():
    p = T.TimingPlan(read_timeout=15.0, retry=2, total_budget=60.0,
                     strategy="sabirli", reason="yavaş hedef")
    out = T.format_plan(p)
    assert "sabirli" in out and "15.0s" in out and "retry=2" in out and "yavaş hedef" in out


def test_plan_from_probe_delege():
    reply = "TIMEOUT: 3\nRETRY: 1\nSTRATEGY: hizli\nREASON: hızlı"
    p = T.plan_from_probe({}, FakeLoop(reply))
    assert p.strategy == "hizli" and p.read_timeout == 3.0


def test_quick_probe_yapisi():
    # ağ davranışından bağımsız: her zaman host anahtarlı dict döner
    r = T.quick_probe("http://nonexistent.invalid")
    assert isinstance(r, dict) and r["host"] == "nonexistent.invalid"
    assert "dns_ok" in r and "error" in r
