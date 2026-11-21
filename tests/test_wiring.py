"""Yapisal sozlesmeler: bolunmus loop'ta olu kod ve sessiz koruma hatalari olmasin."""
import inspect
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_mixin_metotlari_golgelenmiyor():
    """AgentLoop kendi govdesinde bir mixin metodunu tekrar tanimlarsa mixin kopyasi olu koddur."""
    from agent.loop import AgentLoop
    own = {k for k, v in AgentLoop.__dict__.items() if inspect.isfunction(v)}
    shadowed = {}
    for base in AgentLoop.__mro__[1:]:
        if base.__name__.endswith("Mixin"):
            for k, v in base.__dict__.items():
                if inspect.isfunction(v) and k in own:
                    shadowed.setdefault(k, []).append(base.__name__)
    assert not shadowed, f"mixin metodu loop.py'de tekrar tanimli (olu kod): {shadowed}"


def test_ogrenme_ve_toolsmith_canli_yolda():
    """Ogrenme katmani canli yoldaki _run_with_method'a bagli olmali (loop_method.py)."""
    from agent.loop import AgentLoop
    fn = AgentLoop._run_with_method
    assert fn.__module__ == "agent.loop_method"
    src = inspect.getsource(fn)
    for needle in ("Learner(", "Toolsmith(", "learn_from("):
        assert needle in src, needle


def test_method_py_eksik_arac_kurulumu_heartbeatli():
    src = (ROOT / "agent" / "method.py").read_text()
    assert "fix_missing" in src and "heartbeat.communicate" in src
    assert "subprocess.run(action, shell=True, capture_output=True" not in src, \
        "komut heartbeat'siz calisiyor: hang izleme yanlis alarm verir"


def test_hakem_dosyalari_gercekten_var():
    """judge_files'ta yazim hatasi koruma sagladigini sanip sessizce bosa gider."""
    from config import CONFIG
    missing = [f for f in CONFIG.judge_files if not (ROOT / f).exists()]
    assert not missing, missing
    assert "agent/heartbeat.py" in CONFIG.judge_files


def _loop_stub():
    from types import SimpleNamespace
    from agent.loop import AgentLoop
    lp = object.__new__(AgentLoop)
    lp.infos, lp.client = [], object()
    lp.on_info = lp.infos.append
    lp.on_success = lp.infos.append
    lp._green = lp.infos.append
    lp.memory = SimpleNamespace(summary=lambda: "eski bellek", add_fact=lambda *_: None)
    return lp


def _patch_katmanlar(monkeypatch, scope_ok=True):
    """expert/method/learn/toolsmith'i sahtele; cagri sirasini kaydet."""
    import agent.expert, agent.method, agent.learn, agent.toolsmith
    calls, seen = [], {}

    class FakeLearner:
        def __init__(self, client, on_info=None): pass
        def check_scope(self, msg):
            calls.append("scope"); return scope_ok, "kapsam disi"
        def prepare(self, msg):
            calls.append("ders"); return "DERS-METNI"
        def learn_from(self, msg, runner=None, report=None):
            calls.append("ogren")

    class FakeToolsmith:
        def __init__(self, on_info=None): pass
        def prepare(self, msg, client):
            calls.append("arac"); return "ARAC-METNI"

    class FakeRunner:
        memory_notes = []
        def __init__(self, **kw):
            seen.update(kw)
        def run(self):
            calls.append("calis"); return "RAPOR"

    monkeypatch.setattr(agent.expert, "get_expertise", lambda *a, **k: {"domain": "x", "steps": []})
    monkeypatch.setattr(agent.method, "MethodRunner", FakeRunner)
    monkeypatch.setattr(agent.learn, "Learner", FakeLearner)
    monkeypatch.setattr(agent.toolsmith, "Toolsmith", FakeToolsmith)
    return calls, seen


def test_canli_yol_ders_ve_arac_baglama_eklenir(monkeypatch):
    calls, seen = _patch_katmanlar(monkeypatch)
    out = _loop_stub()._run_with_method("bir gorev")
    assert out == "RAPOR"
    assert calls == ["scope", "arac", "ders", "calis", "ogren"]
    assert "ARAC-METNI" in seen["memory_summary"] and "DERS-METNI" in seen["memory_summary"]
    assert seen["memory_summary"].startswith("eski bellek")


def test_kapsam_disi_gorev_calistirilmaz(monkeypatch):
    calls, _ = _patch_katmanlar(monkeypatch, scope_ok=False)
    assert _loop_stub()._run_with_method("x") == "kapsam disi"
    assert "calis" not in calls
