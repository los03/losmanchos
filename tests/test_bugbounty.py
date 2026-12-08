"""agent/bugbounty.py: kategori/hedef tespiti, bağlam, onbellekli recon, _run (ağsız)."""
import agent.bugbounty as BB
from agent import crtcache


def test_detect_category():
    assert BB.detect_category("xss ve sqli ara") == "web_vuln"
    assert BB.detect_category("nmap ile port tara") == "network"
    assert BB.detect_category("subdomain recon subfinder") == "web_recon"
    assert BB.detect_category("merhaba nasılsın") is None
    assert BB.detect_category("") is None


def test_detect_category_buyuk_kucuk_harf():
    assert BB.detect_category("XSS bul") == "web_vuln"


def test_extract_target_oncelik_url():
    assert BB.extract_target("tara https://a.example.com/x ve b.com") == "https://a.example.com/x"


def test_extract_target_domain_ve_ip():
    assert BB.extract_target("testphp.vulnweb.com xss") == "vulnweb.com"
    assert BB.extract_target("10.0.0.5 nmap") == "10.0.0.5"
    assert BB.extract_target("hedef yok") == ""


def test_build_context_ve_format():
    ctx = BB.build_context("https://t.example.com xss testi")
    assert ctx.category == "web_vuln"
    assert ctx.target == "https://t.example.com"
    assert ctx.tools_needed and ctx.strategy
    out = BB.format_context(ctx)
    assert "web_vuln" in out and "Hedef: https://t.example.com" in out


def test_build_context_alakasiz_none():
    assert BB.build_context("bugün hava güzel") is None
    assert BB.is_bugbounty_message("bugün hava güzel") is False
    assert BB.is_bugbounty_message("sqli dene") is True


def test_format_context_bos():
    assert BB.format_context(None) == ""
    assert BB.format_context(BB.BugBountyContext()) == ""


def test_detect_tools_anahtarlari(monkeypatch):
    monkeypatch.setattr(BB.shutil, "which", lambda n: "/x/" + n if n == "nmap" else None)
    t = BB.detect_tools()
    assert t["nmap"] is True and t["subfinder"] is False
    assert set(t) == set(BB._TOOL_CHECKS)


def test_recon_crtsh_onbellekten_ag_yok(monkeypatch):
    crtcache.clear()
    crtcache.put("t.com", {"b.t.com", "a.t.com"})
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("ağ çağrıldı")))
    assert BB.recon_crtsh("t.com", log=lambda *a: None) == ["a.t.com", "b.t.com"]
    crtcache.clear()


def test_run_hata_yutar_bos_doner():
    msgs = []
    assert BB._run(["__olmayan_komut_xyz__"], timeout=3, log=msgs.append) == ""
    assert msgs and "hata" in msgs[0]


def test_run_stdout_strip():
    assert BB._run(["echo", "merhaba"], timeout=5) == "merhaba"


# --- recon_nuclei (ağsız: subprocess + shutil.which mock) ---
def _fake_run(stdout):
    import types
    def run(cmd, input=None, capture_output=None, text=None, timeout=None):
        return types.SimpleNamespace(stdout=stdout, stderr="", returncode=0)
    return run


def test_recon_nuclei_bos_hedef():
    assert BB.recon_nuclei([]) == []
    assert BB.recon_nuclei("") == []


def test_recon_nuclei_arac_yoksa_bos(monkeypatch):
    monkeypatch.setattr(BB.shutil, "which", lambda n: None)
    assert BB.recon_nuclei(["http://a.com"]) == []


def test_recon_nuclei_jsonl_ayikla_ve_sirala(monkeypatch):
    monkeypatch.setattr(BB.shutil, "which", lambda n: "/usr/bin/nuclei")
    lines = "\n".join([
        '{"template-id":"tech-detect","info":{"name":"Nginx","severity":"info"},"matched-at":"http://a.com","type":"http"}',
        '{"template-id":"CVE-2021-1234","info":{"name":"RCE","severity":"critical"},"matched-at":"http://a.com/x","type":"http"}',
        'olmayan satır',
        '{"template-id":"xss","info":{"name":"Reflected XSS","severity":"medium"},"host":"http://a.com","type":"http"}',
    ])
    monkeypatch.setattr(BB.subprocess, "run", _fake_run(lines))
    res = BB.recon_nuclei(["http://a.com"])
    assert len(res) == 3
    # kritik en başta (severity sıralaması)
    assert res[0]["severity"] == "critical" and res[0]["template"] == "CVE-2021-1234"
    assert res[0]["url"] == "http://a.com/x"
    # host alanı url'ye düşer
    assert any(r["url"] == "http://a.com" and r["severity"] == "medium" for r in res)


def test_recon_nuclei_timeout_bos(monkeypatch):
    monkeypatch.setattr(BB.shutil, "which", lambda n: "/usr/bin/nuclei")
    def boom(*a, **k):
        raise BB.subprocess.TimeoutExpired(cmd="nuclei", timeout=1)
    monkeypatch.setattr(BB.subprocess, "run", boom)
    assert BB.recon_nuclei(["http://a.com"]) == []


# --- write_bug_report: nuclei bulguları rapora girer (para yolu) ---
class _EchoClient:
    """complete() verilen prompt'u aynen döndürür — prompt içeriğini test etmek için."""
    def __init__(self):
        self.last = None
    def complete(self, prompt, system_prompt="", task_type="chat"):
        self.last = (prompt, system_prompt)
        yield "RAPOR>>> " + prompt


def test_rapor_sadece_nuclei_ile_uretilir():
    c = _EchoClient()
    nuc = [{"severity": "critical", "template": "CVE-2021-44228", "name": "Log4Shell", "url": "http://a.com", "type": "http"}]
    out = BB.write_bug_report("http://a.com", [], c, nuclei=nuc)
    assert out  # scanner bulgusu olmasa da nuclei kritiği rapor üretir
    assert "CVE-2021-44228" in out and "Log4Shell" in out
    assert "CVSS" in out  # submit'e hazır format istendi


def test_rapor_nuclei_info_dusuk_rapora_girmez():
    c = _EchoClient()
    nuc = [{"severity": "info", "template": "tech-detect", "name": "Nginx", "url": "http://a.com", "type": "http"}]
    assert BB.write_bug_report("http://a.com", [], c, nuclei=nuc) == ""


def test_rapor_client_yoksa_bos():
    nuc = [{"severity": "high", "template": "x", "name": "y", "url": "z", "type": "http"}]
    assert BB.write_bug_report("http://a.com", [], None, nuclei=nuc) == ""


# --- recon_gau (ağsız) ---
def test_recon_gau_arac_yoksa_bos(monkeypatch):
    monkeypatch.setattr(BB.shutil, "which", lambda n: None)
    assert BB.recon_gau("a.com") == []


def test_recon_gau_paramli_url_one_alinir(monkeypatch):
    monkeypatch.setattr(BB.shutil, "which", lambda n: "/usr/bin/gau")
    monkeypatch.setattr(BB, "_run", lambda *a, **k: "\n".join([
        "http://a.com/static/x.js",
        "http://a.com/search?q=1",
        "http://a.com/static/x.js",   # tekrar → tekilleşir
        "noturl",
        "http://a.com/p?id=5",
    ]))
    res = BB.recon_gau("a.com")
    assert len(res) == 3                     # tekil + geçerli
    assert res[0].endswith(("?q=1", "?id=5")) # paramlı URL'ler önce
    assert res[-1] == "http://a.com/static/x.js"


def test_recon_nuclei_hiz_siniri_hep_verilir(monkeypatch):
    import subprocess
    from agent.scope import DEFAULT_RATE
    monkeypatch.setattr(BB.shutil, "which", lambda x: "/bin/nuclei")
    cmds = []

    def fake(cmd, **k):
        cmds.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
    monkeypatch.setattr(BB.subprocess, "run", fake)
    BB.recon_nuclei(["http://a.com"])
    BB.recon_nuclei(["http://a.com"], rate=4)
    assert cmds[0][cmds[0].index("-rl") + 1] == str(DEFAULT_RATE)
    assert cmds[1][cmds[1].index("-rl") + 1] == "4"
