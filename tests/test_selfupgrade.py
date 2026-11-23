"""selfupgrade birim testleri: preflight önerilerini LLM ile uygulama + güvenlik.

selfupgrade artık tam-yazma YAPMAZ: değişikliği self_editor.propose'a devreder
(PATCH-ONLY politika; self_editor ile tek güvenlik zemini). Güvenlik kapıları:
önizleme (confirm=False yazmaz), kod bloğu yoksa/çok kısaysa atla, boyut-küçülme
(shrink) koruması, syntax hatasında yazmama, hakem dosyası reddi, propose reddi,
import hatasında geri alma. BASE monkeypatch ile temp'e alınır."""
import pytest
from agent import selfupgrade as SU
from agent.preflight import Suggestion, PreflightResult
from agent.self_editor import PatchResult


class FakeLoop:
    def __init__(self, reply): self._reply = reply
    def _ask(self, prompt, task_type="command"): return self._reply


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(SU, "BASE", tmp_path)
    (tmp_path / "agent").mkdir()
    # yeterince büyük bir hedef dosya (shrink guard anlamlı olsun)
    (tmp_path / "agent" / "scanner.py").write_text(
        "# scanner\n" + "x = 1\n" * 60, encoding="utf-8")
    return tmp_path


def _sg(area="scanner", msg="SQLi taraması ekle"):
    return Suggestion("medium", area, msg, auto_fixable=True, fix_hint="scan_sqli ekle")


# ─── apply_suggestion güvenlik kapıları ───

def test_dosya_yoksa_bildirir(base):
    r = SU.apply_suggestion(FakeLoop("```python\nx=1\n```"), _sg(area="intent"))
    assert "Dosya yok" in r               # agent/intent.py temp'te yok


def test_confirm_false_onizleme_yazmaz(base):
    f = base / "agent" / "scanner.py"
    orig = f.read_text(encoding="utf-8")
    big = "def scan_sqli():\n    return True\n" * 20
    r = SU.apply_suggestion(FakeLoop(f"```python\n{big}```"), _sg(), confirm=False)
    assert r.startswith("ONERI") and "uygula" in r
    assert f.read_text(encoding="utf-8") == orig     # yazmadı


def test_kod_blogu_yoksa_atlar(base):
    r = SU.apply_suggestion(FakeLoop("sadece düz metin, blok yok"), _sg(), confirm=True)
    assert "python blogu yok" in r


def test_cok_kisa_kod_atlar(base):
    r = SU.apply_suggestion(FakeLoop("```python\nx=1\n```"), _sg(), confirm=True)
    assert "cok kisa" in r


def test_shrink_korumasi_dosyayi_korur(base):
    f = base / "agent" / "scanner.py"
    orig = f.read_text(encoding="utf-8")
    # >=50 krk ama eski dosyanın %60'ından küçük -> reddet
    kisa_ama_gecerli = "def f():\n    return 1  # " + "y" * 40 + "\n"
    r = SU.apply_suggestion(FakeLoop(f"```python\n{kisa_ama_gecerli}```"), _sg(), confirm=True)
    assert "kesmis" in r or "kucuk" in r
    assert f.read_text(encoding="utf-8") == orig     # DOSYA KORUNDU


def test_syntax_hatali_kod_yazilmaz(base):
    f = base / "agent" / "scanner.py"
    orig = f.read_text(encoding="utf-8")
    # yeterince büyük ama syntax bozuk
    bozuk = "def kirik(:\n    bu bozuk\n" + "# dolgu\n" * 60
    r = SU.apply_suggestion(FakeLoop(f"```python\n{bozuk}```"), _sg(), confirm=True)
    assert "SYNTAX" in r.upper()
    assert f.read_text(encoding="utf-8") == orig     # yazılmadı


# ─── PATCH-ONLY politika: self_editor.propose'a devir ───

def _valid_code():
    return "# scanner\n" + "x = 1\n" * 55 + "def scan_sqli():\n    return True\n"


def test_hakem_dosyasi_reddedilir(base, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "judge_files", ("agent/scanner.py",))
    r = SU.apply_suggestion(FakeLoop(f"```python\n{_valid_code()}```"), _sg(), confirm=True)
    assert "Hakem dosyasi" in r


def test_propose_e_devreder_basari(base, monkeypatch):
    import agent.self_editor as SE
    captured = {}
    class FakeEd:
        def propose(self, rel, new, reason="", require_approval=None):
            captured["rel"] = rel; captured["new"] = new
            return PatchResult(True, rel, "patched")
    monkeypatch.setattr(SE, "get_self_editor", lambda: FakeEd())
    import subprocess
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    r = SU.apply_suggestion(FakeLoop(f"```python\n{_valid_code()}```"), _sg(), confirm=True)
    assert "Uygulandi (patch)" in r
    assert captured["rel"] == "agent/scanner.py"      # self_editor'a devredildi (tam yazma yok)


def test_propose_reddederse_patch_only_mesaji(base, monkeypatch):
    import agent.self_editor as SE
    monkeypatch.setattr(SE, "get_self_editor",
                        lambda: type("E", (), {"propose": lambda self, rel, new, reason="", require_approval=None:
                                               PatchResult(False, rel, "rejected", error="çok büyük")})())
    r = SU.apply_suggestion(FakeLoop(f"```python\n{_valid_code()}```"), _sg(), confirm=True)
    assert "patch-only politika" in r


def test_import_hatasinda_geri_alinir(base, monkeypatch):
    f = base / "agent" / "scanner.py"
    orig = f.read_text(encoding="utf-8")
    import agent.self_editor as SE
    # propose dosyayı 'değiştirdi' (simüle: biz bozuk içerik yazalım), sonra import fail
    def _propose(self, rel, new, reason="", require_approval=None):
        (base / rel).write_text("bozuk import tetikler\n", encoding="utf-8")
        return PatchResult(True, rel, "patched")
    monkeypatch.setattr(SE, "get_self_editor", lambda: type("E", (), {"propose": _propose})())
    import subprocess
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: type("R", (), {"returncode": 1, "stdout": "", "stderr": "ImportError"})())
    r = SU.apply_suggestion(FakeLoop(f"```python\n{_valid_code()}```"), _sg(), confirm=True)
    assert "Import hatasi, geri alindi" in r
    assert f.read_text(encoding="utf-8") == orig      # birebir eski içeriğe döndü


# ─── auto_upgrade filtreleme ───

@pytest.fixture
def fake_preflight(monkeypatch):
    def _make(issues):
        res = PreflightResult()
        for s in issues:
            res.issues.append(s)
        import agent.preflight as PF
        monkeypatch.setattr(PF, "run_preflight", lambda: res)
    return _make


def test_auto_upgrade_high_asla(fake_preflight, monkeypatch):
    fake_preflight([Suggestion("high", "scanner", "kritik", auto_fixable=True)])
    monkeypatch.setattr(SU, "apply_suggestion", lambda *a, **k: "✅ ok")
    r = SU.auto_upgrade(FakeLoop(""))
    assert "oneri yok" in r.lower()        # high elendi -> uygulanabilir yok


def test_auto_upgrade_medium_opsiyonel(fake_preflight, monkeypatch):
    fake_preflight([Suggestion("medium", "scanner", "orta", auto_fixable=True)])
    calls = {"n": 0}
    def _stub(*a, **k):
        calls["n"] += 1; return "✅ ok"
    monkeypatch.setattr(SU, "apply_suggestion", _stub)
    # auto_medium=False -> uygulanmaz
    r0 = SU.auto_upgrade(FakeLoop(""), auto_medium=False)
    assert "oneri yok" in r0.lower() and calls["n"] == 0
    # auto_medium=True -> uygulanır
    r1 = SU.auto_upgrade(FakeLoop(""), auto_medium=True)
    assert calls["n"] == 1 and "1/1" in r1


def test_auto_upgrade_fixlenemez_atlanir(fake_preflight, monkeypatch):
    fake_preflight([Suggestion("low", "scanner", "elle", auto_fixable=False)])
    monkeypatch.setattr(SU, "apply_suggestion", lambda *a, **k: "✅ ok")
    r = SU.auto_upgrade(FakeLoop(""))
    assert "oneri yok" in r.lower()


def test_auto_upgrade_agent_yoksa_atlar(fake_preflight):
    fake_preflight([Suggestion("low", "scanner", "düzelt", auto_fixable=True)])
    r = SU.auto_upgrade(None)
    assert "atlandi" in r and "agent yok" in r
