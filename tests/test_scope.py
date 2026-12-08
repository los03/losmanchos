"""scope: kapsam dışına aktif tarama gitmesin (OUT>IN, wildcard, CIDR, yol öneki, konservatif varsayılan)."""
import json

from agent.scope import Scope


def test_varsayilan_yalniz_hedef_ve_alt_alanlari():
    s = Scope.default_for("example.com")
    assert s.allows("example.com") and s.allows("api.example.com") and s.allows("https://a.b.example.com/x")
    assert not s.allows("evil-example.com") and not s.allows("example.com.evil.io") and not s.allows("cdn.other.net")


def test_wildcard_apex_haric_ve_out_in_i_yener():
    s = Scope(["*.example.com"], ["admin.example.com", "*.staging.example.com"])
    assert s.allows("www.example.com") and not s.allows("example.com")          # *.x apex'i kapsamaz
    assert not s.allows("admin.example.com") and not s.allows("a.staging.example.com")


def test_cidr_ve_yol_oneki():
    s = Scope(["203.0.113.0/24", "example.com"], ["example.com/internal"])
    assert s.allows("203.0.113.9") and not s.allows("203.0.114.1")
    assert s.allows("https://example.com/public/a") and not s.allows("https://example.com/internal/x")
    assert not s.allows("https://example.com/internal")


def test_filter_sirayi_korur_ve_dusenleri_verir():
    s = Scope.default_for("a.io")
    ok, drop = s.filter(["x.a.io", "b.com", "a.io", "y.org"])
    assert ok == ["x.a.io", "a.io"] and drop == ["b.com", "y.org"]
    ok2, _ = s.filter([{"u": "https://z.a.io"}, {"u": "https://q.net"}], key=lambda d: d["u"])
    assert len(ok2) == 1


def test_dosyadan_yukle_ve_bozuksa_varsayilan(tmp_path):
    (tmp_path / "example.com.json").write_text(json.dumps({"in": ["*.example.com"], "out": ["x.example.com"]}))
    s = Scope.load("example.com", root=tmp_path)
    assert s.allows("a.example.com") and not s.allows("x.example.com")
    (tmp_path / "bad.io.json").write_text("{bozuk")
    assert Scope.load("bad.io", root=tmp_path).allows("w.bad.io")                 # bozuk -> konservatif varsayılan
    assert not Scope.load("yok.io", root=tmp_path).allows("baska.com")


def test_expert_mode_kapsam_filtresini_kullaniyor():
    import inspect
    from agent import bugbounty
    src = inspect.getsource(bugbounty.run_expert_mode)
    assert "Scope.load(domain)" in src and src.count("scope.filter(") >= 3 and "scope.allows(domain)" in src


def test_parallel_recon_kapsam_disini_eler(monkeypatch):
    from agent import bugbounty as bb
    monkeypatch.setattr(bb, "recon_crtsh", lambda d, log=None: ["a.t.io", "x.other.com", "t.io"])
    monkeypatch.setattr(bb, "recon_wayback", lambda d, log=None, limit=None: ["https://a.t.io/x", "https://cdn.evil.net/y"])
    out = bb.parallel_recon("t.io", tools={}, log=lambda *a: None)
    assert out["subdomains"] == ["a.t.io", "t.io"] and out["wayback"] == ["https://a.t.io/x"]


def test_domain_recon_kapsam_ve_nmap_korumasi(monkeypatch, tmp_path):
    import json
    from agent import bugbounty as bb
    from agent.domains import bugbounty as dom
    (tmp_path / "state" / "scope").mkdir(parents=True)
    (tmp_path / "state" / "scope" / "t.io.json").write_text(json.dumps({"in": ["*.t.io"], "out": []}))   # apex DIŞARIDA
    monkeypatch.chdir(tmp_path)
    called = []
    monkeypatch.setattr(bb, "recon_crtsh", lambda d, log=None: ["a.t.io", "t.io", "q.zz.com"])
    monkeypatch.setattr(bb, "recon_wayback", lambda d, log=None, limit=None: [])
    monkeypatch.setattr(bb, "recon_nmap", lambda d, log=None: called.append(d) or ["80/tcp"])
    monkeypatch.setattr(bb, "detect_tools", lambda: {"nmap": True})
    out = dom.recon("t.io", log=lambda *a: None)
    assert out["subdomains"] == ["a.t.io"] and called == [] and out["ports"] == []


def test_hiz_siniri_varsayilan_ve_programdan(tmp_path):
    from agent.scope import DEFAULT_RATE
    assert Scope.default_for("a.io").rate_limit() == DEFAULT_RATE
    assert Scope(["a.io"], rate=5).rate_limit() == 5
    assert Scope(["a.io"], rate="x").rate_limit() == DEFAULT_RATE and Scope(["a.io"], rate=0).rate_limit() == DEFAULT_RATE
    (tmp_path / "a.io.json").write_text(json.dumps({"in": ["*.a.io"], "rate": 3}), encoding="utf-8")
    assert Scope.load("a.io", root=tmp_path).rate_limit() == 3
    assert "hız=3/sn" in Scope.load("a.io", root=tmp_path).describe()
