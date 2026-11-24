"""Bug bounty hedef çıkarma: mesajda URL yoksa sessizce varsayılana DÜŞMEZ, sorar."""
import re


def _loop():
    from agent.loop import AgentLoop
    lp = AgentLoop.__new__(AgentLoop)
    lp.on_info = lambda s: None
    lp.on_command = lambda s: None
    lp.on_output = lambda o, ok: None
    return lp


TARGET_RE = re.compile(r'(https?://[^\s]+|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})')


def test_hedefsiz_mesaj_sorar():
    lp = _loop()
    out = lp._run_bugbounty_shortcut("pasif test yap bu siteye")
    assert "Hedef belirtilmedi" in out and "YETKİLİ" in out
    # demo.testfire.net yalnızca ÖNERİ metninde geçer, taranmaz
    assert "Recon" not in out and "🔬" not in out


def test_hedef_regex_url_bulur():
    # URL/domain varsa regex yakalar -> 'sorma' dalına girilmez
    assert TARGET_RE.search("testphp.vulnweb.com pasif test") is not None
    assert TARGET_RE.search("http://x.com tara") is not None
    # URL yoksa yakalamaz -> sorar
    assert TARGET_RE.search("pasif test yap bu siteye") is None
