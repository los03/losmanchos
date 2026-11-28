"""BEYIN-V11 sonrasi: /tasarruf komutu artik gunluk butce + gorev ortalamasinin yaninda
bu turun baglam dokumunu (sistem/arac/gecmis/dosya bileseni basina tahmini boyut) da gosterir.
"""
import losmanchos
from tools.meter import prompt_breakdown


class _Split:
    def __init__(self):
        self.msgs = []

    def status(self, m=""):
        self.msgs.append(str(m))


class _Ctx:
    def summary(self):
        return "ozet baglam"


class _Mem:
    def summary(self):
        return "ozet bellek"


class _FakeLoop:
    """prompt_breakdown'in ihtiyac duydugu asgari yuzey: _system_prompt + context/memory."""
    def __init__(self):
        self.context = _Ctx()
        self.memory = _Mem()

    def _system_prompt(self, task_type="full"):
        return ("SISTEM " * (50 if task_type == "full" else 10)).strip()


def test_prompt_breakdown_temel_bilesenler():
    bd = prompt_breakdown(_FakeLoop())
    assert bd.get("sistem (tam)", 0) > bd.get("sistem (yalin/sohbet)", 0) > 0
    assert bd.get("gecmis ozeti (context)") == len("ozet baglam")
    assert bd.get("bellek ozeti (memory)") == len("ozet bellek")


def test_prompt_breakdown_patlayan_bilesen_digerlerini_bozmaz():
    class _Yarim(_FakeLoop):
        def _system_prompt(self, task_type="full"):
            if task_type == "full":
                raise RuntimeError("bum")
            return "ok"
    bd = prompt_breakdown(_Yarim())
    assert "sistem (tam)" not in bd
    assert bd.get("sistem (yalin/sohbet)") == len("ok")


def test_c_tasarruf_baglam_dokumu_yazdirir(monkeypatch):
    from agent import budget
    monkeypatch.setattr(budget, "status", lambda: {"mode": "off"})
    split = _Split()
    ok = losmanchos._c_tasarruf("", "/tasarruf", client=None, loop=_FakeLoop(), st={}, split=split)
    assert ok is True
    joined = "\n".join(split.msgs)
    assert "baglam dokumu" in joined
    assert "sistem (tam)" in joined
