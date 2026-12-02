"""agent/ortam.py: ortam/yetenek sondası — yer tespiti, yetenekler, sır VARLIĞI (değer yok)."""
from agent import ortam


def test_venue_github_actions(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert ortam.venue() == "github-actions"


def test_venue_termux(monkeypatch):
    for k in ("GITHUB_ACTIONS", "CI", "GITHUB_RUN_ID"):        # CI runner'da da yesil kalsin
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PREFIX", "/data/data/com.termux/files/usr")
    assert ortam.venue() == "termux"


def test_termux_caps_which_ile(monkeypatch):
    monkeypatch.setattr(ortam.shutil, "which",
                        lambda n: "/x/" + n if n in ("termux-notification", "termux-torch") else None)
    caps = ortam._termux_caps()
    assert caps.get("notification") is True and caps.get("torch") is True
    assert "battery-status" not in caps


def test_permissions_sir_varligi_degersiz(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "ghp_gizli_deger")
    monkeypatch.setenv("DEEPSEEK_TOKEN", "sk-gizli")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    perm = ortam._permissions()
    assert "GH_TOKEN" in perm["sir_env_var"] and "DEEPSEEK_TOKEN" in perm["sir_env_var"]
    # DEĞER asla sızmamalı
    import json
    assert "ghp_gizli_deger" not in json.dumps(perm) and "sk-gizli" not in json.dumps(perm)


def test_probe_ve_summary_sir_degeri_icermez(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "ghp_sizmaz_123")
    p = ortam.probe()
    assert "venue" in p and "bins" in p and "yetki" in p and "ts" in p
    s = ortam.summary(p)
    assert "ghp_sizmaz_123" not in s and "GH_TOKEN" in s        # ad var, değer yok


def test_probe_hatada_cokmez(monkeypatch):
    monkeypatch.setattr(ortam, "_permissions", lambda: (_ for _ in ()).throw(RuntimeError("x")))
    p = ortam.probe()
    assert p["venue"] == "?" and "hata" in p                    # zarif düşüş


def test_disdunya_web_ve_tarayici(monkeypatch):
    """_disdunya: web_getir + tarayıcı + termux-open-url tespit eder."""
    monkeypatch.setattr(ortam.shutil, "which",
                        lambda n: "/x/" + n if n in ("chromium", "termux-open-url", "curl") else None)
    dd = ortam._disdunya()
    assert dd.get("web_getir") in ("httpx", "curl")        # bu ortamda httpx var
    assert "chromium" in dd.get("tarayici", []) and "termux-open-url" in dd.get("tarayici", [])


def test_disdunya_mcp_sunuculari(monkeypatch, tmp_path):
    """mcp.json'daki sunucular 'dış dünya'da görünür."""
    (tmp_path / "mcp.json").write_text('{"servers": {"github": {}, "losmanchos": {}}}')
    monkeypatch.setenv("LOS_BASE_DIR", str(tmp_path))
    dd = ortam._disdunya()
    assert dd.get("mcp") == ["github", "losmanchos"]


def test_probe_disdunya_icerir(monkeypatch):
    p = ortam.probe()
    assert "disdunya" in p and isinstance(p["disdunya"], dict)


def test_summary_disdunya_satiri(monkeypatch):
    p = {"venue": "termux", "disdunya": {"web_getir": "httpx", "tarayici": ["firefox"], "mcp": ["losmanchos"]}}
    s = ortam.summary(p)
    assert "dışdünya:" in s and "web" in s and "mcp:losmanchos" in s
