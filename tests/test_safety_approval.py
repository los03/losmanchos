"""needs_approval tekilleşti: gerçek (APPROVAL_REQUIRED) tanım kaldı, ölü hep-False gitti."""
from agent import safety


def test_needs_approval_gercek_calisir():
    ok, reason = safety.needs_approval("rm -rf x")
    assert ok is True and reason                      # riskli -> onay gerektirir (gerçek mantık)
    assert safety.needs_approval("ls -la")[0] is False


def test_tek_tanim():
    import inspect, re
    src = inspect.getsource(safety)
    assert src.count("def needs_approval") == 1       # çift tanım yok
