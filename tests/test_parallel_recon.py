"""Paralel recon: eşzamanlı çalışır, biri takılırsa diğerleri beklemez, timeout atlar."""
import time
import agent.bugbounty as BB


def test_paralel_calisir_ve_birlesir(monkeypatch):
    monkeypatch.setattr(BB, "recon_crtsh", lambda d, log=None: ["a.x.com", "b.x.com"])
    monkeypatch.setattr(BB, "recon_wayback", lambda d, log=None: ["http://x.com/1"])
    monkeypatch.setattr(BB, "recon_nmap", lambda d, log=None: ["80", "443"])
    out = BB.parallel_recon("x.com", tools={"nmap": True})
    assert out["subdomains"] == ["a.x.com", "b.x.com"]
    assert out["wayback"] == ["http://x.com/1"]
    assert out["ports"] == ["80", "443"]


def test_takilan_kaynak_digerlerini_beklemez(monkeypatch):
    def slow(d, log=None):
        time.sleep(5); return ["geç"]
    monkeypatch.setattr(BB, "recon_crtsh", slow)              # takılır
    monkeypatch.setattr(BB, "recon_wayback", lambda d, log=None: ["http://x.com/hizli"])
    monkeypatch.setattr(BB, "recon_nmap", lambda d, log=None: [])
    t0 = time.time()
    out = BB.parallel_recon("x.com", tools={}, timeouts={"crtsh": 1, "wayback": 5, "nmap": 5})
    dt = time.time() - t0
    assert out["wayback"] == ["http://x.com/hizli"]       # hızlı olan geldi
    assert out["subdomains"] == []           # takılan timeout'ta atlandı
    assert dt < 3                            # crt.sh'yi 5s beklemedi (1s timeout)


def test_nmap_yoksa_calismaz(monkeypatch):
    monkeypatch.setattr(BB, "recon_crtsh", lambda d, log=None: [])
    monkeypatch.setattr(BB, "recon_wayback", lambda d, log=None: [])
    called = {"nmap": False}
    def _n(d, log=None): called["nmap"] = True; return []
    monkeypatch.setattr(BB, "recon_nmap", _n)
    BB.parallel_recon("x.com", tools={})     # nmap False
    assert called["nmap"] is False
