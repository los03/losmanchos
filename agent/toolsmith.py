# -*- coding: utf-8 -*-
"""Eksik araç kurucu (tek dosya, stdlib). Orkestra şefi "araç yok" diye durmaz.

Güvenlik modeli (sessiz kurulum ama kontrollü):
  - Bilinen araç  -> RECIPES sırasıyla: pkg -> pip -> GitHub release -> git clone (yalnız listedeki kaynaklar)
  - Bilinmeyen ad -> SADECE `pkg` deposu (küratörlü). pip/GitHub/git'e LLM'in uydurduğu isimle gidilmez
                     (typosquat / rastgele binary riski).
  - Ad doğrulaması regex; kabuk enjeksiyonu yok (argüman listesi).
Önbellek: state/toolbox.json (başarısız denemeyi 1 saat tekrar etmez -> kurulum döngüsü olmaz).
Env: LOS_TOOLS=0 kapatır · LOS_TOOLS_MAX=8 (görev başına araç planı üst sınırı)
"""
import json
import os
import re
import shutil
import stat
import subprocess
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

ENABLED = os.environ.get("LOS_TOOLS", "1") != "0"
MAX_PLAN = int(os.environ.get("LOS_TOOLS_MAX", "8"))
FAIL_TTL = 3600
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._+-]{0,30}$")

RECIPES = {
    "java": ["pkg:openjdk-17"], "keytool": ["pkg:openjdk-17"],
    "apktool": ["pkg:apktool"],
    "jadx": ["pkg:jadx", r"gh:skylot/jadx:^jadx-[\d.]+\.zip$:bin/jadx"],
    "aapt": ["pkg:aapt"], "aapt2": ["pkg:aapt2"],
    "dex2jar": ["pkg:dex2jar"], "d2j-dex2jar": ["pkg:dex2jar"],
    "apksigner": ["pkg:apksigner"], "zipalign": ["pkg:zipalign"],
    "nmap": ["pkg:nmap"],
    "nikto": ["pkg:nikto", "git:https://github.com/sullo/nikto.git:program/nikto.pl"],
    "sqlmap": ["pkg:sqlmap", "pip:sqlmap"],
    "ffuf": ["pkg:ffuf"], "gobuster": ["pkg:gobuster"],
    "radare2": ["pkg:radare2"], "r2": ["pkg:radare2"],
    "curl": ["pkg:curl"], "wget": ["pkg:wget"], "jq": ["pkg:jq"], "git": ["pkg:git"],
    "unzip": ["pkg:unzip"], "zip": ["pkg:zip"], "file": ["pkg:file"],
    "strings": ["pkg:binutils"], "objdump": ["pkg:binutils"], "readelf": ["pkg:binutils"],
    "xxd": ["pkg:xxd"], "rg": ["pkg:ripgrep"], "openssl": ["pkg:openssl-tool"],
    "whois": ["pkg:whois"], "dig": ["pkg:dnsutils"], "node": ["pkg:nodejs"],
    "python": ["pkg:python"], "pip": ["pkg:python-pip"], "proot-distro": ["pkg:proot-distro"],
    "mitmproxy": ["pip:mitmproxy"],
}
ALIAS = {"python3": "python", "pip3": "pip", "nodejs": "node", "ripgrep": "rg", "dnsutils": "dig"}
DEPS = {"jadx": ["java"], "apktool": ["java"], "dex2jar": ["java"], "d2j-dex2jar": ["java"],
        "apksigner": ["java"], "nikto": ["perl"]}
RECIPES["perl"] = ["pkg:perl"]
# Görev anahtar kelimesi -> muhtemel araçlar (LLM planına ek, ucuz ön filtre)
KEYWORDS = [
    (r"\bapk\b|smali|apktool|dex\b|android", ["java", "apktool", "jadx", "aapt"]),
    (r"nmap|port tar", ["nmap"]), (r"sqlmap|sql injection|sqli", ["sqlmap"]),
    (r"nikto", ["nikto"]), (r"\bffuf\b|fuzz", ["ffuf"]), (r"whois", ["whois"]),
]


def _beat():
    try:
        from agent.heartbeat import beat
        beat()
    except Exception:
        pass


def _bin_dir():
    p = os.environ.get("PREFIX")
    d = Path(p) / "bin" if p and Path(p, "bin").is_dir() else Path.home() / ".local" / "bin"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sh(argv, timeout=900):
    """Argüman listesiyle çalıştır; uzun kurulumda guard hang saymasın diye beat atar.
    Çıktıyı satır satır okur (communicate() tekrar-çağrı tuhaflığına girmeden), Toolsmith._tick
    bu arada ayrı bir iş parçacığından ilerleme mesajı basar."""
    _beat()
    try:
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, text=True, errors="replace", bufsize=1)
    except Exception as e:
        return 127, str(e)
    lines = []

    def reader():
        for line in p.stdout:
            lines.append(line.rstrip("\n"))
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    t0 = time.time()
    while p.poll() is None:
        _beat()
        if time.time() - t0 > timeout:
            p.kill()
            t.join(timeout=2)
            return 124, "\n".join(lines) + "\n⏱ zaman aşımı"
        time.sleep(0.5)
    t.join(timeout=2)
    return p.returncode, "\n".join(lines)


def _http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "losmanchos-toolsmith", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def _download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "losmanchos-toolsmith"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


class Toolsmith:
    def __init__(self, base=None, run=None, which=None, http_json=None, download=None, on_info=None):
        if base is None:
            try:
                from config import CONFIG
                base = CONFIG.state_dir
            except Exception:
                base = Path(__file__).resolve().parent.parent / "state"
        self.base = Path(base)
        self.file = self.base / "toolbox.json"
        self.run = run or sh
        self.which = which or shutil.which
        self.http_json = http_json or _http_json
        self.download = download or _download
        self.say = on_info or (lambda s: None)
        self.opt = Path(os.environ.get("LOS_OPT", str(Path.home() / ".local" / "opt")))

    # ── durum ────────────────────────────────────────────────
    def _load(self):
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save(self, d):
        try:
            self.base.mkdir(parents=True, exist_ok=True)
            self.file.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def norm(name):
        n = (name or "").strip().lower()
        n = ALIAS.get(n, n)
        return n if NAME_RE.match(n) else ""

    # ── kurulum ──────────────────────────────────────────────
    def _pm(self):
        return ["pkg", "install", "-y"] if self.which("pkg") else ["apt-get", "install", "-y"]

    def _tick(self, tag, fn):
        """fn() calisirken ~7 sn'de bir 'hala calisiyor' mesaji bas (donuk gorunmesin).
        fn senkron/engelleyici olabilir; test icin enjekte edilen sahte run() ile de uyumlu
        (bu sadece ayri bir iplikten self.say cagirir, fn'nin imzasina dokunmaz)."""
        done = threading.Event()
        t0 = time.time()

        def ticker():
            while not done.wait(7):
                self.say(f"  ⏳ {tag}... ({int(time.time() - t0)}s)")
        th = threading.Thread(target=ticker, daemon=True)
        th.start()
        try:
            return fn()
        finally:
            done.set()
            th.join(timeout=1)

    def _pkg(self, spec, tool):
        rc, out = self._tick(f"{tool} kuruluyor (pkg: {spec})", lambda: self.run(self._pm() + [spec]))
        return rc == 0 and bool(self.which(tool)), out[-200:]

    def _pip(self, spec, tool):
        rc, out = self._tick(f"{tool} kuruluyor (pip: {spec})", lambda: self.run(["pip", "install", spec]))
        return rc == 0 and bool(self.which(tool)), out[-200:]

    def _link(self, tool, target):
        bd = _bin_dir()
        link = bd / tool
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(target)
        os.environ["PATH"] = f"{bd}{os.pathsep}{os.environ.get('PATH', '')}"

    def _gh(self, spec, tool):
        """GitHub release indir + çıkar. İndirilen .zip her zaman silinir (başarı/başarısız fark etmez) —
        yalnızca çıkarılmış binary dest/ altında kalır, eski sürümün zip'i birikmez."""
        repo, pat, binrel = spec.split(":", 2)
        self.say(f"  🔎 {tool}: GitHub release aranıyor ({repo})")
        rel = self.http_json(f"https://api.github.com/repos/{repo}/releases/latest")
        asset = next((a for a in rel.get("assets", []) if re.search(pat, a.get("name", ""))), None)
        if not asset:
            return False, "uygun release asset yok"
        dest = self.opt / tool
        dest.mkdir(parents=True, exist_ok=True)
        z = dest / asset["name"]
        result = [False, "?"]
        try:
            self._tick(f"{tool} indiriliyor ({asset['name']})",
                       lambda: self.download(asset["browser_download_url"], z))
            with zipfile.ZipFile(z) as zf:
                root = dest.resolve()
                for m in zf.namelist():  # zip-slip koruması
                    if not (dest / m).resolve().is_relative_to(root):
                        return False, "güvensiz arşiv yolu"
                zf.extractall(dest)
        finally:
            z.unlink(missing_ok=True)  # indirilen arşiv her durumda temizlenir, dosya birikmesin
        exe = dest / binrel
        if not exe.exists():
            return False, f"{binrel} arşivde yok"
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
        self._link(tool, exe)
        return bool(self.which(tool)), ""

    def _git(self, spec, tool):
        url, entry = spec.rsplit(":", 1)
        dest = self.opt / tool
        if not dest.exists():
            rc, out = self._tick(f"{tool} klonlanıyor ({url})",
                                 lambda: self.run(["git", "clone", "--depth", "1", url, str(dest)]))
            if rc != 0:
                shutil.rmtree(dest, ignore_errors=True)  # yarım klon kalmasın
                return False, out[-200:]
        exe = dest / entry
        if not exe.exists():
            return False, f"{entry} yok"
        runner = {"pl": "perl", "py": "python"}.get(exe.suffix.lstrip("."), "")
        wrapper = _bin_dir() / tool
        wrapper.write_text(f"#!/bin/sh\nexec {runner} '{exe}' \"$@\"\n".replace("exec  ", "exec "), encoding="utf-8")
        wrapper.chmod(0o755)
        os.environ["PATH"] = f"{_bin_dir()}{os.pathsep}{os.environ.get('PATH', '')}"
        return bool(self.which(tool)), ""

    def _install(self, tool):
        recipes = RECIPES.get(tool) or [f"pkg:{tool}"]  # bilinmeyen ad: yalnız pkg
        errs = []
        for r in recipes:
            kind, spec = r.split(":", 1)
            try:
                ok, why = {"pkg": self._pkg, "pip": self._pip, "gh": self._gh, "git": self._git}[kind](spec, tool)
            except Exception as e:
                ok, why = False, f"{type(e).__name__}: {e}"
            if ok:
                return {"ok": True, "how": r.split(":")[0] + ":" + spec[:40]}
            errs.append(f"{kind}: {why.strip()[-80:]}")
        return {"ok": False, "error": " | ".join(errs)[:300]}

    def ensure(self, names):
        """names -> {tool: {ok, how|error}}. Kurulu olanı dokunmaz."""
        out, db = {}, self._load()
        for raw in names:
            n = self.norm(raw)
            if not n:
                out[str(raw)[:30]] = {"ok": False, "error": "geçersiz araç adı"}
                continue
            if n in out:
                continue
            if self.which(n):
                out[n] = {"ok": True, "how": "kurulu"}
                continue
            prev = db.get(n, {})
            if not prev.get("ok", True) and time.time() - prev.get("ts", 0) < FAIL_TTL:
                out[n] = {"ok": False, "error": "az önce denendi: " + prev.get("error", "?")[:120], "cached": True}
                continue
            for dep in DEPS.get(n, []):
                if not self.which(dep):
                    out.update(self.ensure([dep]))
            self.say(f"📦 {n} kuruluyor...")
            res = self._install(n)
            db[n] = {**res, "ts": time.time()}
            out[n] = res
            self.say(f"  {'✅' if res['ok'] else '❌'} {n}: {res.get('how') or res.get('error')}")
        self._save(db)
        return out

    # ── ihtiyaç tespiti ──────────────────────────────────────
    def plan(self, task, client=None):
        low = task.lower()
        names = []
        for pat, tools in KEYWORDS:
            if re.search(pat, low):
                names += tools
        if client is not None:
            try:
                raw = "".join(client.complete(
                    "Görev: " + task[:800] + "\n\nBunu yapmak için GEREKEN komut satırı araçlarının (Termux/Linux) "
                    "yalnızca binary adlarını ver. Zaten her sistemde olanları (ls, cat, grep) yazma. "
                    "Sadece JSON dizi, en çok 6: [\"apktool\", ...]", task_type="chat"))
                from agent.learn import parse_json
                lst = parse_json(raw)
                if isinstance(lst, list):
                    names += [x for x in lst if isinstance(x, str)]
            except Exception:
                pass
        seen, res = set(), []
        for n in names:
            n = self.norm(n)
            if n and n not in seen:
                seen.add(n)
                res.append(n)
        return res[:MAX_PLAN]

    def prepare(self, task, client=None):
        """Plan çıkar, eksikleri kur, bağlam metni döndür."""
        if not ENABLED:
            return ""
        names = self.plan(task, client)
        if not names:
            return ""
        res = self.ensure(names)
        ok = [n for n, r in res.items() if r.get("ok")]
        bad = {n: r.get("error", "?") for n, r in res.items() if not r.get("ok")}
        lines = ["## ARAÇ DURUMU (kurulum otomatik denendi)"]
        if ok:
            lines.append("Hazır: " + ", ".join(ok))
        for n, e in bad.items():
            lines.append(f"KURULAMADI: {n} ({e[:100]}). Bunu kullanma; alternatif araç ya da yöntem seç.")
        return "\n".join(lines)

    def fix_missing(self, output):
        """Komut çıktısındaki 'X: command not found' araçlarını kur. -> kurulanlar"""
        if not ENABLED:
            return []
        names = re.findall(r"(?:^|[\s:])([A-Za-z0-9][\w.+-]{0,30}): (?:command )?not found", output or "", flags=re.M)
        names = [n for n in dict.fromkeys(names) if self.norm(n)]
        if not names:
            return []
        res = self.ensure(names[:3])
        return [n for n, r in res.items() if r.get("ok") and r.get("how") != "kurulu"]
