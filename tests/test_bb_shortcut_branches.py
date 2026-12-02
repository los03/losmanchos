"""P9 davranış kilidi: _run_bugbounty_shortcut (recon / eski tarayıcı yolu / rapor / yorum).
Bölmeden ÖNCE eski kodda yazıldı. Ağ yok: recon, tarayıcı, rapor ve LLM sahte."""
import sys
from types import SimpleNamespace as NS

import pytest

from agent.loop import AgentLoop


class _Client:
    session_id = "fake"
    raise_on_complete = False
    def create_session(self): return "fake"
    def get_last_message_id(self): return 0
    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        self.last_prompt = prompt
        if self.raise_on_complete:
            raise RuntimeError("llm yok")
        yield "LLM yorumu"


@pytest.fixture
def lp(tmp_path, monkeypatch):
    import config
    for n in ("state", "work", "base"):
        (tmp_path / n).mkdir()
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    monkeypatch.setattr(config.CONFIG, "prompt_refine", False)
    l = AgentLoop(_Client())
    l.compactor.threshold = 9999
    l.infos, l.asked = [], []
    l.on_info = lambda m="", *a, **k: l.infos.append(str(m))
    monkeypatch.setattr(l, "_ask", lambda p, task_type="chat", **k: (l.asked.append(p), "PLAN: sec")[1])
    monkeypatch.setattr(l, "_iterative_improve", lambda **k: "")
    # motor hata verir -> eski tarayıcı yoluna düşülür
    def boom(*a, **k): raise RuntimeError("motor yok")
    monkeypatch.setattr(l, "_run_with_method", boom)
    import agent.bugbounty as BB
    monkeypatch.setattr(BB, "detect_tools", lambda: {"nmap": False}, raising=False)
    monkeypatch.setattr(BB, "parallel_recon",
                        lambda d, t, log=None: {"subdomains": ["a." + d], "wayback": ["/w"], "ports": [80]}, raising=False)
    monkeypatch.setattr(BB, "analyze_with_llm",
                        lambda r, c, log=None: {"summary": "ozet", "interesting": ["x"]}, raising=False)
    monkeypatch.setattr(BB, "write_bug_report", lambda t, f, c, log=None: "RAPOR\nsatir2", raising=False)
    return l


def _scanner(findings, ua=None, raises=None, seen=None):
    class PS:
        def __init__(self, target, **k):
            if seen is not None:
                seen["target"] = target
        def run(self, kinds=None, show_progress=False, recon_context=None):
            if seen is not None:
                seen["kinds"], seen["recon"] = kinds, recon_context
            if raises:
                raise raises
            return NS(findings=findings, ua_tested=ua or [])
    mod = NS(Scanner=object, ParallelScanner=PS)
    return mod


def _use(monkeypatch, mod):
    monkeypatch.setitem(sys.modules, "agent.scanner", mod)


F_OK = NS(ok=True, severity="high", kind="xss", detail="yansıtılan", evidence="<script>" * 30)
F_NO = NS(ok=False, severity="info", kind="sqli", detail="temiz", evidence="")


def test_recon_sonucu_motora_gecer(lp, monkeypatch):
    got = {}
    def motor(msg, target=None, extra_context="", recon=None):
        got.update(target=target, recon=recon, extra=extra_context)
        return "motor"
    monkeypatch.setattr(lp, "_run_with_method", motor)
    assert lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap") == "motor"
    r = got["recon"]
    assert r["domain"] == "testphp.vulnweb.com" and r["subdomains"] == ["a.testphp.vulnweb.com"]
    assert r["wayback"] == ["/w"] and r["ports"] == [80] and r["llm_analysis"]["summary"] == "ozet"
    assert any("Recon basliyor: testphp.vulnweb.com" in i for i in lp.infos)


def test_recon_hatasi_motoru_engellemez(lp, monkeypatch):
    import agent.bugbounty as BB
    monkeypatch.setattr(BB, "parallel_recon", lambda *a, **k: (_ for _ in ()).throw(OSError("ag")), raising=False)
    got = {}
    monkeypatch.setattr(lp, "_run_with_method", lambda m, target=None, extra_context="", recon=None: got.setdefault("r", recon) or "ok")
    lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert got["r"]["subdomains"] == [] and any("recon hata: ag" in i for i in lp.infos)


def test_eski_yol_bulgu_formati_ve_yorum(lp, monkeypatch):
    seen = {}
    _use(monkeypatch, _scanner([F_OK, F_NO], ua=["u1", "u2", "u3", "u4"], seen=seen))
    out = lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert out == "LLM yorumu"
    assert "[BULUNDU] [high] xss -> yansıtılan" in lp.infos
    assert "[temiz] sqli -> temiz" in lp.infos
    assert any(i.startswith("   kanit: ") and len(i) <= len("   kanit: ") + 120 for i in lp.infos)
    assert any(i.startswith("🔍 UA: u2\nu3\nu4") for i in lp.infos)       # son 3 UA
    assert seen["recon"]["domain"] == "testphp.vulnweb.com"
    assert "Test sonuçları (HAM VERİ)" in lp.client.last_prompt and "[BULUNDU]" in lp.client.last_prompt


def test_eski_yol_rapor_yalniz_bulgu_varsa(lp, monkeypatch):
    calls = []
    import agent.bugbounty as BB
    monkeypatch.setattr(BB, "write_bug_report", lambda t, f, c, log=None: (calls.append(f), "R1\nR2")[1], raising=False)
    _use(monkeypatch, _scanner([F_NO]))
    lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert calls == []
    _use(monkeypatch, _scanner([F_OK]))
    lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert len(calls) == 1 and calls[0] == [F_OK]
    assert "R1" in lp.infos and "─" * 50 in lp.infos


def test_eski_yol_bos_sonuc(lp, monkeypatch):
    _use(monkeypatch, _scanner([]))
    lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert "(tarama sonucu alinamadi)" in lp.infos


def test_tarayici_hatasi(lp, monkeypatch):
    _use(monkeypatch, _scanner([], raises=ValueError("boom")))
    assert lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap") == "Tarama yapilamadi: boom"


def test_tarayici_yuklenemedi(lp, monkeypatch):
    monkeypatch.setitem(sys.modules, "agent.scanner", None)   # import -> ImportError
    out = lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert out.startswith("Tarayici yuklenemedi:")


def test_erisim_sorunu_plan_istenir(lp, monkeypatch):
    f = NS(ok=False, severity="info", kind="Hedef Erişimi", detail="erisilemedi", evidence="")
    _use(monkeypatch, _scanner([f]))
    lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert len(lp.asked) == 1 and "Hedefi DEGISTIRME" in lp.asked[0] and "testphp.vulnweb.com" in lp.asked[0]


def test_erisim_sorunu_yoksa_plan_istenmez(lp, monkeypatch):
    _use(monkeypatch, _scanner([F_OK]))
    lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert lp.asked == []


def test_llm_hatasinda_ham_sonuc_doner(lp, monkeypatch):
    lp.client.raise_on_complete = True
    _use(monkeypatch, _scanner([F_OK]))
    out = lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert out.startswith("LLM Hatası: llm yok") and "Ham sonuç:" in out and "[BULUNDU]" in out


def test_oz_elestiri_parametreleri(lp, monkeypatch):
    got = {}
    monkeypatch.setattr(lp, "_iterative_improve", lambda **k: (got.update(k), "")[1])
    _use(monkeypatch, _scanner([F_OK]))
    lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap")
    assert got["task_type"] == "guvenlik testi" and got["max_iter"] == 10
    assert got["target"].startswith("http") or "testphp.vulnweb.com" in got["target"]
    assert got["findings"].startswith("[BULUNDU]")


def test_oz_elestiri_hatasi_yutulur(lp, monkeypatch):
    monkeypatch.setattr(lp, "_iterative_improve", lambda **k: (_ for _ in ()).throw(RuntimeError("x")))
    _use(monkeypatch, _scanner([F_OK]))
    assert lp._run_bugbounty_shortcut("testphp.vulnweb.com xss testi yap") == "LLM yorumu"
    assert any("Oz elestiri dongusu hatasi: x" in i for i in lp.infos)
