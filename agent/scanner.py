# -*- coding: utf-8 -*-
"""Losmanchos - Genel guvenlik tarayici.
Her test turu icin en iyi payload seti + UA rotasyonu + otomatik algilama.
"""
import re
import time
import json
from dataclasses import dataclass, field
from typing import List, Optional

try:
    import requests
    requests.packages.urllib3.disable_warnings()
    HAS_REQUESTS = True
except Exception:
    HAS_REQUESTS = False

# === UA ROTASYONU ===
UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Android 13; Mobile; rv:120.0) Gecko/120.0 Firefox/120.0",
    "curl/8.0.0",
    "",  # bos (requests default)
]

# === PAYLOAD KUTUPHANESI ===
PAYLOADS = {
    "xss": [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        "\"><svg/onload=alert(1)>",
        "'><script>alert(1)</script>",
        "<body onload=alert(1)>",
        "javascript:alert(1)",
        "<iframe src=javascript:alert(1)>",
        "<svg/onload=alert(1)>",
        "<details open ontoggle=alert(1)>",
        "\"onmouseover=\"alert(1)",
    ],
    "sqli": [
        "'",
        "''",
        "1'",
        "1' -- -",
        "1' OR '1'='1",
        "1' OR 1=1-- -",
        "1 AND SLEEP(2)-- -",
        "'; WAITFOR DELAY '0:0:2'-- -",
        "1' UNION SELECT NULL-- -",
    ],
    "traversal": [
        "../../etc/passwd",
        "..\\..\\windows\\win.ini",
        "....//....//etc/passwd",
        "%2e%2e%2fetc%2fpasswd",
        "..%2f..%2fetc%2fpasswd",
    ],
    "ssrf": [
        "http://127.0.0.1:80",
        "http://localhost:22",
        "file:///etc/passwd",
        "http://169.254.169.254/latest/meta-data/",
    ],
    "open_redirect": [
        "//example.com",
        "https://example.com",
        "//google.com",
        "/\\example.com",
    ],
}

# === ALGILAMA KALIPLARI ===
SIGNS = {
    "sqli": [
        r"you have an error in your sql syntax",
        r"mysql_fetch", r"ora-\d{5}", r"postgresql error",
        r"warning: mysql", r"unclosed quotation mark",
        r"sqlite.*error", r"odbc.*driver", r"microsoft.*sql",
    ],
    "traversal": [
        r"root:.*:0:0:", r"\[fonts\]", r"\[extensions\]",  # linux/win
        r"DAEMON|nobody|www-data",
    ],
    "ssrf": [
        r"root:.*:0:0:", r"ssh-\d", r"<!DOCTYPE html",  # basit sinyal
    ],
}

@dataclass
class Finding:
    kind: str
    ok: bool
    detail: str
    url: str = ""
    payload: str = ""
    evidence: str = ""
    severity: str = "info"   # critical/high/medium/low/info
    ua_used: str = ""
    confidence: float = 0.5  # 0-1

@dataclass
class ScanResult:
    target: str
    findings: List[Finding] = field(default_factory=list)
    ua_tested: List[str] = field(default_factory=list)
    working_ua: str = ""
    raw_log: List[str] = field(default_factory=list)

    def add(self, f: Finding):
        self.findings.append(f)

    def confirmed(self, min_conf: float = 0.6):
        return [f for f in self.findings if f.ok and f.confidence >= min_conf]

    def summary(self) -> str:
        lines = [f"Hedef: {self.target}", f"UA: {self.working_ua or 'default'}"]
        for f in self.findings:
            state = "BULUNDU" if f.ok else "temiz"
            sev = (f" [{f.severity}|%{int(f.confidence*100)}]" + (" OLASI" if f.confidence < 0.5 else "")) if f.ok else ""
            lines.append(f"[{state}]{sev} {f.kind} -> {f.detail}")
        return "\n".join(lines)



def scope_blocked(target: str, root=None):
    """Hedef program kapsamı dışındaysa neden metni, izinliyse None döndürür.
    Kapsam dosyası alan adı (apex) ile anahtarlanır: host'tan başlayıp üst alan adlarına bakılır;
    hiçbiri yoksa konservatif varsayılan (hedef + alt alanları) uygulanır."""
    from pathlib import Path
    from agent.scope import Scope, _host
    h = _host(target)
    if not h:
        return f"hedef çözümlenemedi: {target!r}"
    parts = h.split(".")
    base = Path(root or "state/scope")
    key = h
    for i in range(max(1, len(parts) - 1)):
        cand = ".".join(parts[i:])
        if (base / f"{cand}.json").exists():
            key = cand
            break
    sc = Scope.load(key, root=root)
    if sc.allows(target):
        return None
    return f"{h} kapsam dışı ({sc.describe()})"


class Scanner:
    def __init__(self, target: str, timeout: int = 10, agent_loop=None):
        self.target = target.rstrip("/")
        self.timeout = timeout
        self.agent_loop = agent_loop
        self.result = ScanResult(target=target)
        self.session = requests.Session() if HAS_REQUESTS else None
        if self.session:
            self.session.trust_env = False
        self.timing = None
        self.retry = 1


    def _try_ua(self, path="/"):
        """UA rotasyonu: calisan UA'yi bul."""
        if not self.session:
            return ""
        for ua in UA_POOL:
            try:
                h = {"User-Agent": ua} if ua else {}
                r = self.session.get(self.target + path, headers=h, timeout=self.timeout, verify=False)
                if r.status_code < 500:
                    self.result.working_ua = ua or "(default)"
                    self.result.ua_tested.append(f"{ua[:40] or 'default'} -> {r.status_code}")
                    return ua
            except Exception:
                self.result.ua_tested.append(f"{ua[:40] or 'default'} -> hata")
                continue
        return ""

    def _req(self, path_or_url: str, params=None, method="GET", data=None, headers=None):
        if not self.session:
            return None
        ua = self.result.working_ua
        h = {"User-Agent": ua} if ua and ua != "(default)" else {}
        if headers:
            h.update(headers)
        url = path_or_url if path_or_url.startswith("http") else self.target + path_or_url
        # LLM retry karari (varsayilan 1)
        for attempt in range(self.retry):
            try:
                if method.upper() == "POST":
                    return self.session.post(url, params=params, data=data, headers=h,
                                             timeout=self.timeout, verify=False, allow_redirects=True)
                return self.session.get(url, params=params, headers=h,
                                        timeout=self.timeout, verify=False, allow_redirects=True)
            except Exception as e:
                if attempt == self.retry - 1:
                    return None
                continue
        return None

    def _detect_signs(self, kind: str, text: str) -> str:
        """Metin icinde zafiyet sinyali ara."""
        low = text.lower()
        for pat in SIGNS.get(kind, []):
            m = re.search(pat, low)
            if m:
                idx = max(0, m.start() - 30)
                return text[idx:idx + 150].replace("\n", " ")
        return ""

    def _test_xss_at(self, path: str, param: str, method="GET"):
        """Tek parametrede XSS payload'larini dene."""
        for payload in PAYLOADS["xss"]:
            params = {param: payload}
            r = self._req(path, params=params if method == "GET" else None,
                          method=method, data=params if method == "POST" else None)
            if not r:
                continue
            # Yansima var mi?
            if payload in r.text:
                idx = r.text.find(payload)
                before = r.text[max(0, idx - 40):idx]
                evidence = r.text[max(0, idx - 50):idx + len(payload) + 50].replace("\n", " ")
                # Baglam bazli guven: once attribute, sonra script etiketi, sonra duz metin
                in_attr = re.search(r'=["\'][^"\'<>]*$', before)
                if in_attr:
                    sev, conf = "medium", 0.6
                elif "<script>" in payload and "<script>" in r.text:
                    sev, conf = "high", 0.8
                else:
                    sev, conf = "medium", 0.35
                self.result.add(Finding(
                    kind="Reflected XSS", ok=True,
                    detail=f"{method} {path}?{param}=<payload>",
                    url=self.target + path, payload=payload,
                    evidence=evidence, severity=sev, confidence=conf,
                    ua_used=self.result.working_ua,
                ))
                return True
        return False

    def scan_xss(self):
        """Reflected XSS: form, GET parametreleri, bilinen yollar."""
        # Bilinen yollari dene
        common_paths = ["/", "/search", "/search.jsp", "/search.php", "/?s=", "/index.php"]
        common_params = ["q", "query", "s", "search", "name", "id", "keyword", "term"]

        tried = False
        for path in common_paths:
            for param in common_params:
                if self._test_xss_at(path, param):
                    tried = True
                    break
            if tried:
                break

        # Form bul (basit HTML parse)
        r = self._req("/")
        if r:
            forms = re.findall(r'<form[^>]*action=["\']?([^"\'\s>]*)["\']?[^>]*>', r.text, re.I)
            inputs = re.findall(r'<input[^>]*name=["\']([^"\']+)["\']', r.text, re.I)
            for fpath in forms[:3]:
                for inp in inputs[:5]:
                    if self._test_xss_at(fpath or "/", inp):
                        tried = True

        if not tried:
            self.result.add(Finding(
                kind="Reflected XSS", ok=False,
                detail="denenen parametrelerde yansima yok",
                severity="info", ua_used=self.result.working_ua,
            ))

    def scan_sqli(self):
        """Hata tabanli SQLi."""
        common = [("/search.jsp", "query"), ("/search", "q"), ("/login.jsp", "username"),
                  ("/login", "user"), ("/", "id")]
        found = False
        for path, param in common:
            for payload in PAYLOADS["sqli"][:5]:
                r = self._req(path, params={param: payload})
                if not r:
                    continue
                ev = self._detect_signs("sqli", r.text)
                if ev:
                    self.result.add(Finding(
                        kind="SQL Injection", ok=True,
                        detail=f"GET {path}?{param}=<payload>",
                        url=self.target + path, payload=payload,
                        evidence=ev, severity="high",
                        ua_used=self.result.working_ua, confidence=0.85,
                    ))
                    found = True
                    break
            if found:
                break
        if not found:
            self.result.add(Finding(
                kind="SQL Injection", ok=False,
                detail="hata tabanli bulgu yok (time-based denenmedi)",
                severity="info", ua_used=self.result.working_ua,
            ))

    def scan_headers(self):
        """Guvenlik basliklari."""
        r = self._req("/")
        if not r:
            self.result.add(Finding(kind="Headers", ok=False, detail="baglanti yok"))
            return
        h = {k.lower(): v for k, v in r.headers.items()}
        wanted = ["x-frame-options", "content-security-policy",
                  "strict-transport-security", "x-content-type-options",
                  "referrer-policy", "permissions-policy"]
        missing = [w for w in wanted if w not in h]
        if missing:
            self.result.add(Finding(
                kind="Guvenlik Basliklari", ok=True,
                detail="Eksik: " + ", ".join(missing),
                url=self.target, severity="low",
                evidence="Server: " + h.get("server", "?"),
                ua_used=self.result.working_ua,
            ))
        else:
            self.result.add(Finding(
                kind="Guvenlik Basliklari", ok=False, detail="tumu mevcut",
                severity="info", ua_used=self.result.working_ua,
            ))

    def _baseline(self):
        """Var olmayan yola istek at, soft-404 imzasini (kod, boyut, hash) kaydet."""
        b = getattr(self, "_soft404", None)
        if b is not None:
            return b
        import hashlib
        b = {}
        try:
            r = self._req("/__los_404_probe__")
            if r is not None and getattr(r, "text", None) is not None:
                b = {"status": r.status_code, "len": len(r.text),
                     "hash": hashlib.md5(r.text.encode("utf-8", "ignore")).hexdigest()}
        except Exception:
            b = {}
        self._soft404 = b
        return b

    def _is_soft404(self, r) -> bool:
        """Yanit, sahte-404 sayfasi imzasina uyuyor mu?"""
        import hashlib
        b = self._baseline()
        if not b or b.get("status") != 200 or r.status_code != 200:
            return False
        h = hashlib.md5(r.text.encode("utf-8", "ignore")).hexdigest()
        if h == b["hash"]:
            return True
        return abs(len(r.text) - b["len"]) <= max(30, int(0.05 * b["len"]))

    def scan_dir(self):
        """Pasif dizin/dosya kesfi."""
        probes = ["/robots.txt", "/.git/HEAD", "/backup.zip", "/.env",
                  "/admin/", "/sitemap.xml", "/.htaccess"]
        found = []
        best = 0.0
        validators = {
            "/.git/HEAD": ("ref:",),
            "/.env": ("=",),
            "/robots.txt": ("user-agent", "disallow", "sitemap"),
            "/sitemap.xml": ("<urlset", "<sitemapindex"),
        }
        for p in probes:
            r = self._req(p)
            if not (r and r.status_code == 200 and len(r.text) > 0):
                continue
            if self._is_soft404(r):
                continue
            low = r.text.lower()
            if p in validators:
                if not any(k in low for k in validators[p]):
                    continue
                conf = 0.9
            elif p == "/backup.zip":
                ctype = str((getattr(r, "headers", {}) or {}).get("content-type", "")).lower()
                if "html" in ctype:
                    continue
                conf = 0.7
            else:
                conf = 0.5
            best = max(best, conf)
            found.append(f"{p} ({len(r.text)}b)")
        if found:
            self.result.add(Finding(
                kind="Pasif Kesif", ok=True,
                detail="Bulunan: " + ", ".join(found),
                url=self.target, severity="low",
                ua_used=self.result.working_ua, confidence=best,
            ))
        else:
            self.result.add(Finding(
                kind="Pasif Kesif", ok=False, detail="yok",
                severity="info", ua_used=self.result.working_ua,
            ))

    # ═══════════════════════════════════════════════════════════
    # YENİ TEST KATEGORİLERİ (v2)
    # ═══════════════════════════════════════════════════════════

    def scan_subdomains(self):
        """crt.sh + DNS ile alt alan adı keşfi."""
        import json as _json
        base = self.target.replace("https://", "").replace("http://", "").split("/")[0]
        domain = base.split(":")[0]
        found = []
        # 1) crt.sh (bugbounty recon ile ortak onbellek: tek sorgu)
        try:
            from agent.crtcache import get as _cc_get, put as _cc_put
            _raw = _cc_get(domain)
            if _raw is None:
                r = self.session.get(
                    f"https://crt.sh/?q=%25.{domain}&output=json",
                    timeout=self.timeout, verify=False,
                )
                if r and r.status_code == 200 and r.text.strip().startswith("["):
                    data = _json.loads(r.text)
                    _raw = set()
                    for item in data[:200]:
                        for name in (item.get("name_value") or "").split("\n"):
                            name = name.strip().lower()
                            if name and name.endswith(domain) and "*" not in name:
                                _raw.add(name)
                    _cc_put(domain, _raw)
            if _raw:
                for sub in sorted(n for n in _raw if n != domain)[:30]:
                    found.append(sub)
        except Exception:
            pass
        # 2) Bilinen yaygın alt alanlar
        common = ["api", "dev", "staging", "admin", "mail", "test", "beta",
                  "app", "m", "www", "cdn", "static", "blog", "shop", "vpn"]
        import socket
        for prefix in common:
            sub = f"{prefix}.{domain}"
            try:
                socket.gethostbyname(sub)
                if sub not in found:
                    found.append(sub)
            except Exception:
                continue
        if found:
            self.result.add(Finding(
                kind="Subdomain Kesfi", ok=True,
                detail=f"{len(found)} alt alan: " + ", ".join(found[:15]),
                severity="info",
            ))
        else:
            self.result.add(Finding(kind="Subdomain Kesfi", ok=False, detail="bulunamadi"))

    def scan_api(self):
        """API endpoint ve dokümantasyon keşfi."""
        endpoints = [
            "/api", "/api/", "/api/v1", "/api/v2", "/v1", "/v2",
            "/graphql", "/graphiql", "/swagger.json", "/swagger-ui.html",
            "/openapi.json", "/api-docs", "/docs", "/redoc",
            "/.well-known/security.txt", "/.well-known/openid-configuration",
        ]
        found = []
        for ep in endpoints:
            try:
                r = self._req(ep)
                if r and r.status_code in (200, 201, 204, 301, 302, 401, 403):
                    # 404 sayfası ile aynı mı?
                    found.append(f"{ep} [{r.status_code}]")
                    self.result.add(Finding(
                        kind="API Endpoint", ok=True,
                        detail=f"{ep} -> HTTP {r.status_code}",
                        severity="info",
                    ))
            except Exception:
                continue

    def scan_tech(self):
        """Tech fingerprint: Server, X-Powered-By, generator meta."""
        try:
            r = self._req("/")
            if not r:
                return
            tech = []
            for h in ("Server", "X-Powered-By", "X-Generator", "X-AspNet-Version",
                      "X-Drupal-Cache", "X-WordPress-Cache"):
                v = r.headers.get(h)
                if v:
                    tech.append(f"{h}: {v}")
            # meta generator
            import re as _re
            m = _re.search(r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)',
                           r.text, _re.I)
            if m:
                tech.append(f"meta generator: {m.group(1)}")
            # favicon hash
            try:
                fav = self._req("/favicon.ico")
                if fav and fav.status_code == 200 and fav.content:
                    import hashlib, base64
                    h = base64.encodebytes(hashlib.md5(fav.content).digest()).decode().strip()
                    tech.append(f"favicon-md5: {h}")
            except Exception:
                pass
            if tech:
                self.result.add(Finding(
                    kind="Tech Fingerprint", ok=True,
                    detail="; ".join(tech), severity="info",
                ))
        except Exception:
            pass

    def scan_git(self):
        """Hassas dosya keşfi: .git, .env, backup."""
        sensitive = [
            "/.git/config", "/.git/HEAD", "/.env", "/.env.local",
            "/.env.backup", "/.env.production", "/backup.zip", "/backup.tar.gz",
            "/db.sql", "/dump.sql", "/config.php.bak", "/.DS_Store",
            "/composer.lock", "/package.json", "/.htaccess",
        ]
        for path in sensitive:
            try:
                r = self._req(path)
                if not r:
                    continue
                # 404 ile aynı boyutta mı?
                if r.status_code == 200 and len(r.text) > 5:
                    # gerçekten içerik mi?
                    low = r.text.lower()
                    suspicious = any(k in low for k in [
                        "[core]", "repositoryformatversion", "db_password",
                        "db_host", "app_key", "secret_key", "<html", "<?php",
                    ])
                    if suspicious:
                        self.result.add(Finding(
                            kind="Hassas Dosya", ok=True,
                            detail=f"{path} -> HTTP 200 ({len(r.text)} bayt)",
                            evidence=r.text[:200].replace("\n", " "),
                            severity="high",
                        ))
            except Exception:
                continue

    def scan_cors(self):
        """CORS misconfiguration testi."""
        try:
            r = self._req("/", headers={"Origin": "https://evil.example.com"})
            if not r:
                return
            acao = r.headers.get("Access-Control-Allow-Origin", "")
            acac = r.headers.get("Access-Control-Allow-Credentials", "")
            if "evil.example.com" in acao or acao == "*":
                sev = "high" if acac.lower() == "true" else "medium"
                self.result.add(Finding(
                    kind="CORS Misconfig", ok=True,
                    detail=f"ACAO: {acao} | ACAC: {acac}",
                    severity=sev,
                ))
            else:
                self.result.add(Finding(kind="CORS", ok=False, detail="yansima yok"))
        except Exception:
            pass

    def scan_redirect(self):
        """Open redirect testi."""
        payloads = [
            ("next", "//evil.example.com"),
            ("url", "https://evil.example.com"),
            ("redirect", "//evil.example.com"),
            ("return", "//evil.example.com"),
            ("returnUrl", "//evil.example.com"),
            ("continue", "//evil.example.com"),
        ]
        for param, val in payloads:
            try:
                r = self._req("/", params={param: val})
                if not r:
                    continue
                final = r.url or ""
                if "evil.example.com" in final:
                    self.result.add(Finding(
                        kind="Open Redirect", ok=True,
                        detail=f"?{param}={val} -> {final[:100]}",
                        severity="medium",
                    ))
                    return
            except Exception:
                continue

    def scan_idor(self):
        """IDOR: /user/1 vs /user/2 farkı."""
        candidates = ["/user/1", "/users/1", "/api/user/1", "/api/users/1",
                      "/account/1", "/profile/1"]
        for path in candidates:
            try:
                r1 = self._req(path)
                r2 = self._req(path.replace("/1", "/2"))
                if not r1 or not r2:
                    continue
                if r1.status_code == 200 and r2.status_code == 200 and len(r1.text) > 100:
                    import difflib
                    ratio = difflib.SequenceMatcher(None, r1.text, r2.text).ratio()
                    if ratio < 0.85:
                        conf = 0.7 if ratio < 0.5 else 0.4
                        self.result.add(Finding(
                            kind="IDOR (şüpheli)", ok=True,
                            detail=f"{path} ve {path.replace('/1','/2')} farkli icerik (benzerlik {ratio:.2f})",
                            severity="medium", confidence=conf,
                        ))
                        return
            except Exception:
                continue

    def scan_ratelimit(self):
        """Rate limit: 20 hızlı istek -> 429 var mı."""
        codes = []
        for _ in range(20):
            try:
                r = self._req("/")
                if r:
                    codes.append(r.status_code)
            except Exception:
                codes.append(0)
        has_429 = 429 in codes
        if not has_429 and len(codes) >= 15:
            self.result.add(Finding(
                kind="Rate Limit Yok", ok=True,
                detail=f"20 istekte 429 yok (kodlar: {set(codes)})",
                severity="low",
            ))
        elif has_429:
            self.result.add(Finding(kind="Rate Limit", ok=False,
                                    detail="429 goruldu (iyi)"))

    def scan_ssrf(self):
        """SSRF: ?url=, ?path=, ?file= parametreleri."""
        payloads = [
            ("url", "http://169.254.169.254/latest/meta-data/"),
            ("path", "http://169.254.169.254/"),
            ("file", "file:///etc/passwd"),
            ("dest", "http://127.0.0.1:22/"),
            ("target", "http://localhost:8080/"),
        ]
        for param, val in payloads:
            try:
                r = self._req("/", params={param: val})
                if not r:
                    continue
                low = (r.text or "").lower()
                strong = [k for k in ("ami-id", "root:x:") if k in low]
                weak = [k for k in ("ssh-rsa", "ssh-ed25519") if k in low]
                if strong or weak:
                    conf = 0.85 if strong else 0.4
                    self.result.add(Finding(
                        kind="SSRF (şüpheli)", ok=True,
                        detail=f"?{param}={val}",
                        evidence=r.text[:150], severity="critical", confidence=conf,
                    ))
                    return
            except Exception:
                continue

    def scan_jwt(self):
        """JWT zayıflık: alg:none, zayıf secret."""
        # Authorization header'da token yakala
        try:
            r = self._req("/")
            if not r:
                return
            auth = r.headers.get("Authorization", "")
            if not auth.lower().startswith("bearer "):
                return
            token = auth.split(" ", 1)[1]
            parts = token.split(".")
            if len(parts) != 3:
                return
            import base64, json as _json
            def _b64d(x):
                x += "=" * (-len(x) % 4)
                return base64.urlsafe_b64decode(x)
            header = _json.loads(_b64d(parts[0]))
            if header.get("alg", "").lower() == "none":
                self.result.add(Finding(kind="JWT alg:none", ok=True,
                                        detail="header alg=none", severity="critical"))
        except Exception:
            pass

    def run(self, kinds=None):
        """Ana giris: istenen test turlerini calistir."""
        _why = scope_blocked(self.target)
        if _why:
            self.result.add(Finding(kind="Kapsam", ok=False, detail="TARAMA YAPILMADI: " + _why))
            self.result.raw_log.append("Kapsam koruması: " + _why)
            return self.result
        if not HAS_REQUESTS:
            self.result.add(Finding(kind="Sistem", ok=False, detail="requests kurulu degil"))
            return self.result

        kinds = kinds or {"xss", "sqli", "headers", "dir", "subdomains",
                            "api", "tech", "git", "cors", "redirect",
                            "idor", "ratelimit", "ssrf", "jwt"}
        self.result.raw_log.append(f"UA rotasyonu basliyor ({len(UA_POOL)} UA)...")
        self._try_ua("/")

        # Eski testler
        if "headers" in kinds:
            self.scan_headers()
        if "xss" in kinds:
            self.scan_xss()
        if "sqli" in kinds:
            self.scan_sqli()
        if "dir" in kinds:
            self.scan_dir()
        # Yeni testler (v2)
        if "subdomains" in kinds:
            self.scan_subdomains()
        if "api" in kinds:
            self.scan_api()
        if "tech" in kinds:
            self.scan_tech()
        if "git" in kinds:
            self.scan_git()
        if "cors" in kinds:
            self.scan_cors()
        if "redirect" in kinds:
            self.scan_redirect()
        if "idor" in kinds:
            self.scan_idor()
        if "ratelimit" in kinds:
            self.scan_ratelimit()
        if "ssrf" in kinds:
            self.scan_ssrf()
        if "jwt" in kinds:
            self.scan_jwt()

        return self.result

# ═══════════════════════════════════════════════════════════
# PARALEL TARAMA + PROGRESS BAR
# ═══════════════════════════════════════════════════════════
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock


class ParallelScanner:
    """Thread pool + canli progress bar ile hizli tarama."""
    def __init__(self, target, timeout=10, agent_loop=None, max_workers=10):
        self.target = target.rstrip("/")
        self.timeout = timeout
        self.agent_loop = agent_loop
        self.max_workers = max_workers
        self.lock = Lock()
        self.result = ScanResult(target=target)
        self.session = None
        if HAS_REQUESTS:
            import requests as _rq
            _rq.packages.urllib3.disable_warnings()
            self.session = _rq.Session()
            self.session.trust_env = False
        self._dir_reasons = {}
        self._xss_reasons = {}
        self._sqli_reasons = {}

    def _req(self, path_or_url, params=None, method="GET"):
        if not self.session:
            return None
        url = path_or_url if path_or_url.startswith("http") else self.target + path_or_url
        try:
            if method == "POST":
                return self.session.post(url, params=params, timeout=self.timeout, verify=False, allow_redirects=True)
            return self.session.get(url, params=params, timeout=self.timeout, verify=False, allow_redirects=True)
        except Exception:
            return None

    def _one_xss(self, path, param, payload):
        try:
            r = self._req(path, params={param: payload})
            if r and payload in r.text:
                return (path, param, payload, r.text[:200], True)
        except Exception:
            pass
        return (path, param, payload, "", False)

    def _one_sqli(self, path, param, payload):
        try:
            r = self._req(path, params={param: payload})
            if r:
                low = r.text.lower()
                for pat in SIGNS.get("sqli", []):
                    if re.search(pat, low):
                        return (path, param, payload, r.text[:200], True)
        except Exception:
            pass
        return (path, param, payload, "", False)

    def _wayback_param_pairs(self, recon_context):
        """Wayback'teki GERCEK URL'lerden (yol, parametre) ciftleri cikar.
        Ezber liste degil - hedefte fiilen gorulmus sorgu parametreleri."""
        from urllib.parse import urlparse, parse_qs
        pairs = []
        for u in (recon_context or {}).get("wayback", [])[:200]:
            try:
                pu = urlparse(u)
                if not pu.query:
                    continue
                path = pu.path or "/"
                for param in parse_qs(pu.query).keys():
                    key = (path, param)
                    if key not in pairs:
                        pairs.append(key)
            except Exception:
                continue
        return pairs[:20]

    def _llm_injection_candidates(self, kind, recon_context):
        """LLM'den, bu hedefe OZGU XSS/SQLi (yol, parametre) adaylari iste.
        _llm_dir_candidates ile ayni ilke: sabit/ezberlenmis parametre listesi
        (q, id, search...) YOK - gercek wayback URL'lerinde kullanici girdisi
        alan yerlere dayali akil yurutme."""
        if not self.agent_loop or not hasattr(self.agent_loop, "_ask") or not recon_context:
            return []
        wayback = (recon_context or {}).get("wayback", [])[:40]
        if not wayback:
            return []
        etiket = "XSS (yansiyan girdi)" if kind == "xss" else "SQL Injection (hata/zaman tabanli)"
        prompt = (
            "Sen deneyimli bir bug bounty arastirmacisisin. Asagidaki hedefin "
            f"GERCEK URL verilerine bakarak, {etiket} testi icin bu hedefe OZGU, "
            "mantikli (yol, parametre) adaylari uret.\n\n"
            f"Hedef: {self.target}\n"
            f"Wayback'ten bilinen URL'ler (ornek): {wayback}\n\n"
            "KATI KURAL: Genel/ezberlenmis bir parametre listesi (q, id, search, "
            "query...) dokme YAPMA. YUKARIDAKI gercek URL'lerde kullanici girdisi "
            "alan parametreleri (arama kutusu, filtre, sayfalama, form alani vb.) "
            "tespit et. Veri yoksa veya anlamli bir cikarim yapamiyorsan BOS LISTE "
            "don, uydurma.\n\n"
            "Yanit SADECE JSON liste olarak ver, her eleman "
            '{"path": "/...", "param": "...", "neden": "kisa gerekce, hangi URL\'e dayandigi"}:\n'
            '[{"path": "/ara", "param": "kelime", "neden": "/ara?kelime=.. kalibi wayback\'te gorulüyor"}]\n'
            "En fazla 10 aday uret."
        )
        try:
            raw = self.agent_loop._ask(prompt, task_type="command")
            m = re.search(r"\[.*\]", raw or "", re.DOTALL)
            if not m:
                return []
            cands = json.loads(m.group(0))
            out = []
            for c in cands[:10]:
                if not isinstance(c, dict):
                    continue
                path = c.get("path", "")
                param = c.get("param", "")
                if path and param and path.startswith("/"):
                    out.append((path, param, c.get("neden", "")))
            return out
        except Exception:
            return []

    def _injection_targets(self, kind, recon_context, reasons):
        """XSS/SQLi icin test edilecek (yol, parametre) ciftlerini belirler.
        Oncelik: (1) wayback'te GERCEKTEN gorulen parametreler, (2) LLM'in
        recon verisine dayali ürettigi adaylar. Ikisi de bossa (recon yok
        veya hicbir aday cikmadi) evrensel, kucuk bir fallback'a duser -
        bu durumda artik 'ezber tarama' degil, son care."""
        seen = []

        def _add(path, param, why=""):
            key = (path, param)
            if key not in seen:
                seen.append(key)
                if why:
                    reasons[key] = why

        for path, param in self._wayback_param_pairs(recon_context):
            _add(path, param, "wayback'te gozlenen gercek parametre")

        for path, param, why in self._llm_injection_candidates(kind, recon_context):
            _add(path, param, why)

        if not seen:
            fallback = [("/", "id"), ("/search", "q")] if kind == "sqli" else \
                       [("/", "q"), ("/search", "q"), ("/search", "query")]
            for path, param in fallback:
                _add(path, param)

        return seen[:12]

    def _llm_dir_candidates(self, recon_context):
        """LLM'den, bu hedefe OZGU gerekceli dizin/dosya yolu adaylari iste.
        Sabit wordlist YOK - bug bounty arastirmacisi gibi recon verisine
        (wayback URL kaliplari, hedef yapisi) dayanarak akil yurutme."""
        if not self.agent_loop or not hasattr(self.agent_loop, "_ask"):
            return []
        wayback = (recon_context or {}).get("wayback", [])[:40]
        prompt = (
            "Sen deneyimli bir bug bounty arastirmacisisin. Asagidaki hedefin "
            "GERCEK verilerine bakarak, bu hedefe OZGU, mantikli dizin/dosya yolu "
            "adaylari uret.\n\n"
            f"Hedef: {self.target}\n"
            f"Wayback'ten bilinen URL'ler (ornek): {wayback}\n\n"
            "KATI KURAL: Genel/ezberlenmis bir wordlist dokme (rockyou, common.txt "
            "tarzi) YAPMA. YUKARIDAKI gercek URL kaliplarina, isimlendirme "
            "konvansiyonuna ve olasi framework/dil ipuclarina dayanarak akil yurut. "
            "Ornek: URL'lerde .php uzantisi goruyorsan PHP'ye ozgu backup/config "
            "isimlendirmelerini dusun; bir admin paneli isareti varsa varyantlarini "
            "dusun. Veri yoksa veya anlamli bir cikarim yapamiyorsan BOS LISTE don, "
            "uydurma.\n\n"
            "Yanit SADECE JSON liste olarak ver, her eleman "
            '{"path": "/...", "neden": "kisa gerekce, hangi veriye dayandigi"}:\n'
            '[{"path": "/config.php.bak", "neden": "listproducts.php kalibi PHP '
            'projesine isaret ediyor"}]\n'
            "En fazla 15 aday uret."
        )
        try:
            raw = self.agent_loop._ask(prompt, task_type="command")
            m = re.search(r"\[.*\]", raw or "", re.DOTALL)
            if not m:
                return []
            cands = json.loads(m.group(0))
            out = []
            for c in cands[:15]:
                p = c.get("path", "") if isinstance(c, dict) else ""
                if p and p.startswith("/"):
                    out.append((p, c.get("neden", "")))
            return out
        except Exception:
            return []

    def _one_dir(self, probe):
        try:
            r = self._req(probe)
            if r and r.status_code == 200 and len(r.text) > 0:
                return (probe, f"{len(r.text)}b", True)
        except Exception:
            pass
        return (probe, "", False)

    def _headers(self):
        try:
            r = self._req("/")
            if r:
                h = {k.lower(): v for k, v in r.headers.items()}
                wanted = ["x-frame-options", "content-security-policy",
                          "strict-transport-security", "x-content-type-options",
                          "referrer-policy", "permissions-policy"]
                missing = [w for w in wanted if w not in h]
                return (missing, True)
        except Exception:
            pass
        return ([], False)

    def run(self, kinds=None, show_progress=True, recon_context=None):
        _why = scope_blocked(self.target)
        if _why:
            self.result.add(Finding(kind="Kapsam", ok=False, detail="TARAMA YAPILMADI: " + _why))
            self.result.raw_log.append("Kapsam koruması: " + _why)
            return self.result
        kinds = kinds or {"xss", "sqli", "headers", "dir"}
        tasks = []
        if "headers" in kinds:
            tasks.append(("headers", None))
        if "xss" in kinds:
            for path, param in self._injection_targets("xss", recon_context, self._xss_reasons):
                for payload in PAYLOADS["xss"][:5]:
                    tasks.append(("xss", (path, param, payload)))
        if "sqli" in kinds:
            for path, param in self._injection_targets("sqli", recon_context, self._sqli_reasons):
                for payload in PAYLOADS["sqli"][:3]:
                    tasks.append(("sqli", (path, param, payload)))
        if "dir" in kinds:
            # Evrensel protokol dosyalari (ezber wordlist degil - her pentest'te bakilir)
            for probe in ["/robots.txt", "/.git/HEAD", "/sitemap.xml"]:
                tasks.append(("dir", probe))
            # LLM'in bu hedefe OZGU, recon verisine dayali uretimi (bkz. _llm_dir_candidates)
            llm_candidates = self._llm_dir_candidates(recon_context) if recon_context else []
            for probe, why in llm_candidates:
                self._dir_reasons[probe] = why
                tasks.append(("dir", probe))

        total = len(tasks)
        found_xss = [0]
        found_sqli = [0]
        found_dir = [0]

        # Progress
        progress = None
        pbar = None
        if show_progress:
            try:
                from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
                progress = Progress(
                    SpinnerColumn(),
                    TextColumn("[bold cyan]{task.description}"),
                    BarColumn(bar_width=25),
                    TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                    TextColumn("({task.completed}/{task.total})"),
                    TimeElapsedColumn(),
                )
                progress.start()
                pbar = progress.add_task("Taranıyor", total=total)
            except Exception:
                progress = None
                pbar = None

        def _run(task):
            kind, arg = task
            if kind == "headers":
                res = self._headers()
                if res[1] and res[0]:
                    with self.lock:
                        self.result.add(Finding(kind="Guvenlik Basliklari", ok=True,
                                                detail="Eksik: " + ", ".join(res[0]),
                                                severity="low"))
                return kind
            if kind == "xss":
                path, param, payload = arg
                path_, p_, pl_, ev, ok = self._one_xss(path, param, payload)
                if ok:
                    with self.lock:
                        found_xss[0] += 1
                        why = self._xss_reasons.get((path, param), "")
                        detail = f"GET {path}?{param}" + (f" — {why}" if why else "")
                        self.result.add(Finding(kind="Reflected XSS", ok=True,
                                                detail=detail,
                                                payload=payload, evidence=ev[:150],
                                                severity="high"))
                return kind
            if kind == "sqli":
                path, param, payload = arg
                path_, p_, pl_, ev, ok = self._one_sqli(path, param, payload)
                if ok:
                    with self.lock:
                        found_sqli[0] += 1
                        why = self._sqli_reasons.get((path, param), "")
                        detail = f"GET {path}?{param}" + (f" — {why}" if why else "")
                        self.result.add(Finding(kind="SQL Injection", ok=True,
                                                detail=detail,
                                                payload=payload, evidence=ev[:150],
                                                severity="high"))
                return kind
            if kind == "dir":
                probe, size, ok = self._one_dir(arg)
                if ok:
                    with self.lock:
                        found_dir[0] += 1
                        why = self._dir_reasons.get(probe, "")
                        detail = f"{probe} ({size})" + (f" — {why}" if why else "")
                        self.result.add(Finding(kind="Dizin Kesfi", ok=True,
                                                detail=detail, severity="low"))
                return kind
            return kind

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = [executor.submit(_run, t) for t in tasks]
            for fut in as_completed(futures):
                try:
                    fut.result(timeout=self.timeout + 5)
                except Exception:
                    pass
                if pbar is not None:
                    try:
                        progress.update(pbar, advance=1)
                    except Exception:
                        pass

        if progress is not None:
            try:
                progress.stop()
            except Exception:
                pass

        # Ozet
        if "xss" in kinds and found_xss[0] == 0:
            self.result.add(Finding(kind="Reflected XSS", ok=False,
                                    detail=f"{sum(1 for t in tasks if t[0]=='xss')} denemede yansima yok",
                                    severity="info"))
        if "sqli" in kinds and found_sqli[0] == 0:
            self.result.add(Finding(kind="SQL Injection", ok=False,
                                    detail=f"{sum(1 for t in tasks if t[0]=='sqli')} denemede hata tabanli bulgu yok",
                                    severity="info"))
        if "dir" in kinds and found_dir[0] == 0:
            dir_total = sum(1 for t in tasks if t[0] == "dir")
            self.result.add(Finding(kind="Dizin Kesfi", ok=False,
                                    detail=f"{dir_total} yol denendi (3 standart + LLM uretimi), bulgu yok",
                                    severity="info"))

        return self.result
