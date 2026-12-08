"""scanner.run() hedefi program kapsamıyla doğrulanır; kapsam dışına aktif tarama BAŞLAMAZ (ağsız)."""
import json

from agent.scanner import Scanner, ParallelScanner, ScanResult, scope_blocked


def _yaz(root, alan, inc, out=()):
    d = root / "state" / "scope"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{alan}.json").write_text(json.dumps({"in": list(inc), "out": list(out)}), encoding="utf-8")


def test_varsayilan_hedef_ve_alt_alan_izinli(tmp_path):
    r = tmp_path / "state" / "scope"
    assert scope_blocked("https://example.com", root=r) is None
    assert scope_blocked("api.example.com/x", root=r) is None
    assert scope_blocked("http://127.0.0.1:8080", root=r) is None


def test_apex_kapsam_dosyasi_alt_alan_hedefine_uygulanir(tmp_path):
    _yaz(tmp_path, "example.com", ["*.example.com"], ["admin.example.com"])
    r = tmp_path / "state" / "scope"
    assert scope_blocked("https://www.example.com", root=r) is None
    assert "kapsam dışı" in scope_blocked("https://admin.example.com", root=r)
    assert "kapsam dışı" in scope_blocked("https://example.com", root=r)       # *.x apex'i kapsamaz


def test_cozumlenemeyen_hedef_bloklanir(tmp_path):
    assert scope_blocked("", root=tmp_path) is not None


def _mk(cls, hedef):
    s = cls.__new__(cls)
    s.target = hedef
    s.result = ScanResult(target=hedef)
    return s


def test_scanner_run_kapsam_disi_taramaz(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _yaz(tmp_path, "example.com", ["*.example.com"], ["admin.example.com"])
    s = _mk(Scanner, "https://admin.example.com")
    s._try_ua = lambda *a, **k: (_ for _ in ()).throw(AssertionError("kapsam dışına istek atıldı"))
    res = s.run()
    assert res.findings and res.findings[0].kind == "Kapsam" and not res.findings[0].ok
    assert "TARAMA YAPILMADI" in res.findings[0].detail


def test_parallel_run_kapsam_disi_taramaz(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _yaz(tmp_path, "example.com", ["*.example.com"], ["admin.example.com"])
    s = _mk(ParallelScanner, "https://admin.example.com")
    res = s.run(show_progress=False)
    assert res.findings[0].kind == "Kapsam" and "Kapsam koruması" in res.raw_log[0]
