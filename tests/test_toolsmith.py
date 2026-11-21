import io
import json
import zipfile
from pathlib import Path

from agent import learn
from agent.toolsmith import Toolsmith


class Sys:
    """Sahte sistem: kurulu araç kümesi + çalıştırılan komutlar. pkg install ile 'kurulur'."""
    def __init__(self, installed=(), pkg_ok=(), pip_ok=()):
        self.have, self.cmds = set(installed), []
        self.pkg_ok, self.pip_ok = set(pkg_ok), set(pip_ok)

    def which(self, n):
        return f"/bin/{n}" if n in self.have else None

    def run(self, argv, timeout=900):
        self.cmds.append(argv)
        if argv[0] in ("pkg", "apt-get") and argv[-1] in self.pkg_ok:
            self.have |= {t for t, r in __import__("agent.toolsmith", fromlist=["x"]).RECIPES.items() if f"pkg:{argv[-1]}" in r} | {argv[-1]}
            return 0, "ok"
        if argv[0] == "pip" and argv[-1] in self.pip_ok:
            self.have.add(argv[-1])
            return 0, "ok"
        return 1, "E: paket yok"


def mk(tmp_path, sysm, **kw):
    t = Toolsmith(base=tmp_path, run=sysm.run, which=sysm.which, **kw)
    t.opt = tmp_path / "opt"
    return t


def test_kuruluya_dokunmaz_eksigi_kurar(tmp_path):
    s = Sys(installed={"java"}, pkg_ok={"apktool"})
    r = mk(tmp_path, s).ensure(["java", "apktool"])
    assert r["java"]["how"] == "kurulu" and r["apktool"]["ok"]
    assert [c[-1] for c in s.cmds] == ["apktool"]


def test_bagimlilik_once_kurulur(tmp_path):
    s = Sys(pkg_ok={"openjdk-17", "apktool"})
    r = mk(tmp_path, s).ensure(["apktool"])
    assert r["apktool"]["ok"] and [c[-1] for c in s.cmds] == ["openjdk-17", "apktool"]


def test_basarisiz_onbellege_alinir_dongu_yok(tmp_path):
    s = Sys()
    t = mk(tmp_path, s)
    assert not t.ensure(["nmap"])["nmap"]["ok"]
    n = len(s.cmds)
    r = t.ensure(["nmap"])["nmap"]
    assert not r["ok"] and r.get("cached") and len(s.cmds) == n
    assert json.loads((tmp_path / "toolbox.json").read_text())["nmap"]["ok"] is False


def test_fallback_pkgden_pip_e(tmp_path):
    s = Sys(pip_ok={"sqlmap"})
    r = mk(tmp_path, s).ensure(["sqlmap"])["sqlmap"]
    assert r["ok"] and r["how"].startswith("pip:")


def test_bilinmeyen_ad_sadece_pkg_pip_ve_git_yok(tmp_path):
    s = Sys(pip_ok={"evilpkg"})
    r = mk(tmp_path, s).ensure(["evilpkg"])["evilpkg"]
    assert not r["ok"]                                   # pip'e gidilmedi
    assert all(c[0] in ("pkg", "apt-get") for c in s.cmds)


def test_gecersiz_ad_reddedilir(tmp_path):
    s = Sys()
    r = mk(tmp_path, s).ensure(["rm -rf /", "a;b", "$(x)", ""])
    assert all(not v["ok"] for v in r.values()) and s.cmds == []


def test_gh_release_kurulur_ve_zipslip_reddedilir(tmp_path, monkeypatch):
    def zbytes(entries):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n, c in entries.items():
                z.writestr(n, c)
        return b.getvalue()

    def make(entries):
        s = Sys()
        rel = {"assets": [{"name": "jadx-1.5.0.zip", "browser_download_url": "http://x/jadx.zip"}]}

        def dl(url, dest):
            Path(dest).write_bytes(zbytes(entries))
        t = mk(tmp_path / str(len(entries)), s, http_json=lambda u: rel, download=dl)
        monkeypatch.setenv("PREFIX", str(tmp_path / "prefix"))
        (tmp_path / "prefix" / "bin").mkdir(parents=True, exist_ok=True)
        # which: bin dizinindeki link'i bul
        t.which = lambda n: str(tmp_path / "prefix" / "bin" / n) if (tmp_path / "prefix" / "bin" / n).exists() or n == "java" else None
        return t, s

    t, _ = make({"bin/jadx": "#!/bin/sh\n"})
    ok, why = t._gh(r"skylot/jadx:^jadx-[\d.]+\.zip$:bin/jadx", "jadx")
    assert ok, why
    t2, _ = make({"../evil": "x", "bin/jadx": "y"})
    ok, why = t2._gh(r"skylot/jadx:^jadx-[\d.]+\.zip$:bin/jadx", "jadx2")
    assert not ok and "güvensiz" in why


def test_fix_missing_ve_plan(tmp_path):
    s = Sys(pkg_ok={"nmap"})
    t = mk(tmp_path, s)
    assert t.fix_missing("bash: nmap: command not found\n") == ["nmap"]
    assert t.fix_missing("sh: 1: ls: Permission denied") == []
    assert "apktool" in t.plan("bu apk dosyasını analiz et")
    assert "sqlmap" in t.plan("sql injection dene")


def test_prepare_baglam_ve_kapali(tmp_path, monkeypatch):
    s = Sys(installed={"java", "apktool", "jadx", "aapt"})
    ctx = mk(tmp_path, s).prepare("apk analiz et")
    assert "Hazır" in ctx and "KURULAMADI" not in ctx
    s2 = Sys(installed={"java"})
    ctx2 = mk(tmp_path / "b", s2).prepare("apk analiz et")
    assert "KURULAMADI: apktool" in ctx2
    monkeypatch.setattr("agent.toolsmith.ENABLED", False)
    assert mk(tmp_path / "c", s).prepare("apk analiz et") == ""


# --- arama kalitesi -------------------------------------------------------

DDG = '''<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample-blog.com%2Fidor&amp;rut=abc">IDOR blog</a>
<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fportswigger.net%2Fweb-security%2Faccess-control%2Fidor&amp;rut=d"><b>IDOR</b> - PortSwigger</a>
<a class="result__a" href="https://owasp.org/idor">OWASP IDOR</a>'''


def test_ddg_parse_ve_guvenilir_once():
    res = learn.parse_ddg_html(DDG)
    assert res[1][1] == "https://portswigger.net/web-security/access-control/idor" and res[1][0] == "IDOR - PortSwigger"
    ranked = learn.rank(res + res)               # tekrar elenir
    assert ranked[0][1].startswith("https://portswigger.net") and ranked[1][1].startswith("https://owasp.org")
    assert len(ranked) == 3 and ranked[-1][1].startswith("https://example-blog.com")


def test_sorgu_varyantlari():
    assert any("portswigger" in v for v in learn.query_variants("IDOR nasıl doğrulanır"))
    assert not any("portswigger" in v for v in learn.query_variants("kek nasıl yapılır"))
