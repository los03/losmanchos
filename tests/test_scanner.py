"""agent/scanner.py saf mantık — SIGNS tespiti, Finding/ScanResult, soft404.
Ağ gerektirmeyen kısımlar; evrim kapısı artık scanner'ı test eder."""
from agent.scanner import Scanner, Finding, ScanResult, SIGNS


def _s():
    return Scanner.__new__(Scanner)   # __init__/ağ atlanır


def test_sign_tespiti():
    s = _s()
    ev = s._detect_signs("sqli", "Sayfa: You have an error in your SQL syntax; near X")
    assert "SQL syntax" in ev or "sql syntax" in ev.lower()
    assert s._detect_signs("sqli", "tamamen normal bir sayfa") == ""


def test_signs_tablosu_dolu():
    assert "sqli" in SIGNS and any("sql syntax" in p for p in SIGNS["sqli"])


def test_finding_ve_scanresult():
    r = ScanResult(target="http://x")
    r.add(Finding(kind="xss", ok=True, detail="yansıma", severity="high", confidence=0.8))
    r.add(Finding(kind="sqli", ok=True, detail="şüpheli", confidence=0.3))
    r.add(Finding(kind="headers", ok=False, detail="temiz"))
    conf = r.confirmed(min_conf=0.6)
    assert len(conf) == 1 and conf[0].kind == "xss"     # sadece yüksek güvenli onaylı
    sm = r.summary()
    assert "BULUNDU" in sm and "temiz" in sm and "OLASI" in sm   # düşük güven OLASI


def test_soft404_mantigi():
    s = _s()
    # baseline yoksa soft404 değil
    s._baseline = lambda: None
    class R: status_code = 200; text = "x"
    assert s._is_soft404(R()) is False
    # baseline 200 + aynı uzunluk -> soft404
    s._baseline = lambda: {"status": 200, "hash": "zzz", "len": 1000}
    class R2: status_code = 200; text = "a" * 1010
    assert s._is_soft404(R2()) is True
