"""agent/errfix.py: hata sınıflandırma, LLM'siz kesin çözümler, kurtarma döngüsü."""
from types import SimpleNamespace as NS
import agent.errfix as EF


class _Spin:
    def start(self): pass
    def stop(self): pass


def _res(output="", ok=False, **kw):
    return NS(output=output, ok=ok, timed_out=kw.get("timed_out", False), skipped=kw.get("skipped", ""))


def test_classify_kategoriler():
    assert EF.classify(_res("ModuleNotFoundError: No module named 'bs4'")) == ("modul", "bs4")
    assert EF.classify(_res("x: command not found"))[0] == "yok_komut"
    assert EF.classify(_res("Permission denied"))[0] == "izin"
    assert EF.classify(_res("No such file or directory"))[0] == "yok_dosya"
    assert EF.classify(_res("Connection refused"))[0] == "ag"
    assert EF.classify(_res("SyntaxError: invalid"))[0] == "syntax"
    assert EF.classify(_res("garip bir şey")) == ("bilinmeyen", "")
    assert EF.classify(_res("", timed_out=True)) == ("zaman_asimi", "")


def test_auto_fix_modul_pip_haritasi():
    pre, cmd = EF._auto_fix("modul", "bs4", "python3 x.py", "/w")
    assert pre.endswith("beautifulsoup4") and cmd == "python3 x.py"


def test_auto_fix_modul_enjeksiyon_reddedilir():
    assert EF._auto_fix("modul", "x; rm -rf /", "c", "/w") is None


def test_auto_fix_tmp_yonlendirir():
    pre, cmd = EF._auto_fix("yok_dosya", "", "nmap -oN /tmp/o.txt h", "/w/")
    assert pre == "mkdir -p /w/" and "/tmp/" not in cmd and "/w/o.txt" in cmd


def test_auto_fix_yok():
    assert EF._auto_fix("izin", "", "c", "/w") is None


def test_ilk_denemede_basari(monkeypatch):
    monkeypatch.setattr(EF, "activity", lambda *_: _Spin())
    res, iz = EF.run_with_recovery("a", "ls", lambda c: _res("ok", True), lambda p: "",
                                   lambda c: False, lambda s: None, "/w")
    assert res.ok and iz == "ok"


def test_llm_duzeltir(monkeypatch):
    monkeypatch.setattr(EF, "activity", lambda *_: _Spin())
    calls = []

    def run(c):
        calls.append(c)
        return _res("ok", True) if c == "duzgun" else _res("garip hata")

    ask = lambda p: "```bash\nduzgun\n```"
    res, iz = EF.run_with_recovery("a", "bozuk", run, ask, lambda c: False, lambda s: None, "/w")
    assert res.ok and calls == ["bozuk", "duzgun"] and "2. denemede" in iz


def test_riskli_komut_durdurulur(monkeypatch):
    monkeypatch.setattr(EF, "activity", lambda *_: _Spin())
    res, iz = EF.run_with_recovery("a", "bozuk", lambda c: _res("garip"),
                                   lambda p: "```bash\nrm -rf /\n```",
                                   lambda c: "rm -rf" in c, lambda s: None, "/w")
    assert not res.ok and "riskli" in iz


def test_vazgec_ve_komutsuz_cevap(monkeypatch):
    monkeypatch.setattr(EF, "activity", lambda *_: _Spin())
    r = lambda c: _res("garip")
    _, iz = EF.run_with_recovery("a", "x", r, lambda p: "VAZGEC: imkansiz", lambda c: False, lambda s: None, "/w")
    assert iz.startswith("vazgecildi") and "imkansiz" in iz
    _, iz = EF.run_with_recovery("a", "x", r, lambda p: "bilmiyorum", lambda c: False, lambda s: None, "/w")
    assert "komut uretilmedi" in iz


def test_llm_hatasi_ve_cozulemedi(monkeypatch):
    monkeypatch.setattr(EF, "activity", lambda *_: _Spin())
    def boom(p): raise RuntimeError("kota")
    _, iz = EF.run_with_recovery("a", "x", lambda c: _res("garip"), boom, lambda c: False, lambda s: None, "/w")
    assert iz.startswith("LLM hatasi")
    _, iz = EF.run_with_recovery("a", "x", lambda c: _res("garip"), lambda p: "```bash\ny\n```",
                                 lambda c: False, lambda s: None, "/w", max_attempts=2)
    assert iz.startswith("COZULEMEDI")


def test_atlanan_komut_hemen_doner(monkeypatch):
    monkeypatch.setattr(EF, "activity", lambda *_: _Spin())
    res, iz = EF.run_with_recovery("a", "x", lambda c: _res("", False, skipped="risk"),
                                   lambda p: "", lambda c: False, lambda s: None, "/w")
    assert iz.startswith("atlandi")
