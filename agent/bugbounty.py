"""Bug bounty odaklı analiz — web, api, android, recon."""

import re
from dataclasses import dataclass, field
from typing import List, Optional

def _llm_complete(client, prompt: str, system_prompt: str = "", task_type: str = "chat") -> str:
    """client.complete generator'ini string'e cevir."""
    if not client:
        return ""
    try:
        chunks = []
        for chunk in client.complete(prompt, system_prompt=system_prompt, task_type=task_type):
            if chunk:
                chunks.append(chunk)
        return "".join(chunks)
    except Exception as e:
        return ""



# Bug bounty kategorileri
CATEGORIES = {
    "web_recon": {
        "keywords": ["subdomain", "subdomain", "recon", "keşif", "enum", "asset", "domain", "subfinder", "amass"],
        "tools": ["subfinder", "amass", "httpx", "nuclei", "katana", "gospider"],
        "prompt": "Web recon: subdomain keşfi, canlı host tespiti, endpoint keşfi",
    },
    "web_vuln": {
        "keywords": ["xss", "sqli", "sql injection", "csrf", "ssrf", "lfi", "rfi", "rce", "web vuln", "zafiyet"],
        "tools": ["dalfox", "xsstrike", "sqlmap", "ffuf", "nuclei"],
        "prompt": "Web zafiyet: XSS, SQLi, SSRF, CSRF, LFI, RCE testleri",
    },
    "api_test": {
        "keywords": ["api", "rest", "graphql", "endpoint", "swagger", "openapi", "postman"],
        "tools": ["curl", "jq", "graphql-cop", "kiterunner"],
        "prompt": "API test: endpoint keşfi, auth bypass, IDOR, rate limit",
    },
    "android_recon": {
        "keywords": ["bug bounty", "pentest", "sızma testi", "reverse engineering",
                     "hardcoded secret", "ssl pinning bypass", "root detection bypass"],
        "tools": ["apktool", "jadx", "frida", "objection", "mobsf"],
        "prompt": "Android güvenlik analizi",
    },
    "android_vuln": {
        "keywords": ["android vuln", "intent", "broadcast", "provider", "exported", "deeplink"],
        "tools": ["apktool", "jadx", "drozer", "frida"],
        "prompt": "Android zafiyet: exported component, intent injection, deeplink",
    },
    "network": {
        "keywords": ["network", "port", "nmap", "masscan", "servis", "tcp", "udp"],
        "tools": ["nmap", "masscan", "netcat"],
        "prompt": "Network: port tarama, servis tespiti, banner grabbing",
    },
    "secret_scan": {
        "keywords": ["secret", "api key", "token", "password", "credential", "leak", "sızıntı"],
        "tools": ["grep", "trufflehog", "gitleaks"],
        "prompt": "Secret tarama: API key, token, password, credential",
    },
    "cloud": {
        "keywords": ["aws", "gcp", "azure", "s3", "bucket", "cloud", "iam"],
        "tools": ["awscli", "gcloud", "az", "s3scanner"],
        "prompt": "Cloud: S3 bucket, IAM, misconfiguration",
    },
}


@dataclass
class BugBountyContext:
    category: str = ""
    target: str = ""
    tools_needed: List[str] = field(default_factory=list)
    strategy: str = ""
    safe_checks: List[str] = field(default_factory=list)


def detect_category(message: str) -> Optional[str]:
    """Mesajdan bug bounty kategorisi çıkar."""
    msg_low = message.lower()
    best = None
    best_score = 0
    for cat, data in CATEGORIES.items():
        score = sum(1 for kw in data["keywords"] if kw in msg_low)
        if score > best_score:
            best_score = score
            best = cat
    return best if best_score > 0 else None


def extract_target(message: str) -> str:
    """Hedef domain/URL/IP çıkar."""
    patterns = [
        r'https?://[^\s]+',
        r'\b[\w\-]+\.(?:com|net|org|io|gov|edu|co|dev|app)\b',
        r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b',
    ]
    for pat in patterns:
        m = re.search(pat, message)
        if m:
            return m.group(0)
    return ""


def build_context(message: str) -> Optional[BugBountyContext]:
    """Bug bounty bağlamı oluştur."""
    cat = detect_category(message)
    if not cat:
        return None

    data = CATEGORIES[cat]
    return BugBountyContext(
        category=cat,
        target=extract_target(message),
        tools_needed=data["tools"],
        strategy=data["prompt"],
    )


def is_bugbounty_message(message: str) -> bool:
    """Mesaj bug bounty ile ilgili mi?"""
    return detect_category(message) is not None


def format_context(ctx: BugBountyContext) -> str:
    """Bağlamı okunabilir formatta döndür."""
    if not ctx or not ctx.category:
        return ""
    lines = [
        f"🎯 Bug Bounty: {ctx.category}",
    ]
    if ctx.target:
        lines.append(f"   Hedef: {ctx.target}")
    lines.append(f"   Strateji: {ctx.strategy}")
    if ctx.tools_needed:
        lines.append(f"   Araçlar: {', '.join(ctx.tools_needed[:5])}")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
# UZMAN MODU (HİBRİT)
# ═══════════════════════════════════════════════════════════════

import shutil, subprocess, json
from pathlib import Path
from agent.scope import DEFAULT_RATE

# --- Katman 1: Araç tespiti + kurulum ---
_TOOL_CHECKS = {
    "nmap":       {"pkg": "nmap", "pip": None, "go": None},
    "subfinder":  {"pkg": None, "pip": None, "go": "github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest"},
    "httpx":      {"pkg": None, "pip": None, "go": "github.com/projectdiscovery/httpx/cmd/httpx@latest"},
    "katana":     {"pkg": None, "pip": None, "go": "github.com/projectdiscovery/katana/cmd/katana@latest"},
    "gau":        {"pkg": None, "pip": None, "go": "github.com/lc/gau/v2/cmd/gau@latest"},
    "ffuf":       {"pkg": None, "pip": None, "go": "github.com/ffuf/ffuf/v2@latest"},
    "nuclei":     {"pkg": None, "pip": None, "go": "github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest"},
    "whatweb":    {"pkg": "whatweb", "pip": None, "go": None},
}

def detect_tools() -> dict:
    """Mevcut araçları tespit et."""
    result = {}
    for name in _TOOL_CHECKS:
        result[name] = shutil.which(name) is not None
    return result

def install_tool(name: str, log=print) -> bool:
    """Eksik aracı kur: önce pkg, sonra pip, sonra go."""
    cfg = _TOOL_CHECKS.get(name)
    if not cfg:
        return False
    # pkg
    if cfg.get("pkg"):
        try:
            log(f"  📦 pkg install {cfg['pkg']}...")
            subprocess.run(["pkg", "install", "-y", cfg["pkg"]],
                           capture_output=True, timeout=120)
            if shutil.which(name):
                return True
        except Exception as e:
            log(f"    pkg hata: {e}")
    # pip
    if cfg.get("pip"):
        try:
            log(f"  📦 pip install {cfg['pip']}...")
            subprocess.run(["pip", "install", cfg["pip"]],
                           capture_output=True, timeout=120)
            if shutil.which(name):
                return True
        except Exception as e:
            log(f"    pip hata: {e}")
    # go
    if cfg.get("go"):
        try:
            log(f"  📦 go install {cfg['go']}...")
            subprocess.run(["go", "install", cfg["go"]],
                           capture_output=True, timeout=300)
            gopath = subprocess.run(["go", "env", "GOPATH"],
                                    capture_output=True, text=True).stdout.strip()
            if gopath and (Path(gopath) / "bin" / name).exists():
                return True
        except Exception as e:
            log(f"    go hata: {e}")
    return False

def ensure_tools(needed=("nmap", "subfinder", "httpx", "katana", "gau", "nuclei"),
                 log=print) -> dict:
    """Gerekli araçları kontrol et, eksikleri kur."""
    status = detect_tools()
    for tool in needed:
        if not status.get(tool):
            log(f"  🔧 {tool} yok, kuruluyor...")
            ok = install_tool(tool, log=log)
            status[tool] = ok
            log(f"    {'✅' if ok else '❌'} {tool}")
    return status


# --- Katman 2: Recon pipeline ---
def _run(cmd, timeout=60, log=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if log and r.stderr:
            log(f"    stderr: {r.stderr[:200]}")
        return r.stdout.strip()
    except Exception as e:
        if log:
            log(f"    komut hata: {e}")
        return ""

def recon_crtsh(domain: str, log=print) -> list:
    """crt.sh'ten subdomain'leri çek."""
    import urllib.request, ssl
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    subs = set()
    from agent.crtcache import get as _cc_get, put as _cc_put
    _c = _cc_get(domain)
    if _c is not None:
        log("  crt.sh: onbellekten")
        return sorted(_c)
    try:
        url = f"https://crt.sh/?q=%25.{domain}&output=json"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8", "ignore"))
        for item in data[:500]:
            for name in (item.get("name_value") or "").split("\n"):
                name = name.strip().lower()
                if name and name.endswith(domain) and "*" not in name:
                    subs.add(name)
        _cc_put(domain, subs)
    except Exception as e:
        log(f"  crt.sh hata: {e}")
    return sorted(subs)

def recon_wayback(domain: str, log=print, limit=None) -> list:
    """Wayback Machine'den geçmiş URL'ler. limit=None -> sınırsız.

    Retry: 3 deneme, exponential backoff (1s, 2s, 4s).
    Schemas: https once, http fallback.
    UAs: 3 farkli gercekci user-agent.
    Retryable: 5xx, timeout, URLError. Non-retryable: 4xx.
    """
    import urllib.request, urllib.error, ssl, time
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    _limit_param = f"&limit={limit}" if limit else ""
    _path = f"cdx/search/cdx?url=*.{domain}/*&output=json{_limit_param}&collapse=urlkey"

    _user_agents = [
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    ]
    _schemas = ["https", "http"]

    last_err = None
    for attempt in range(3):
        # Deneme basina: UA degistir, schema sirala
        ua = _user_agents[attempt % len(_user_agents)]
        # 2. ve 3. denemede schema sirasini ters cevir
        schema = _schemas[attempt % len(_schemas)] if attempt < 2 else _schemas[0]
        api = f"{schema}://web.archive.org/{_path}"
        try:
            req = urllib.request.Request(api, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=60, context=ctx) as resp:
                raw = resp.read().decode("utf-8", "ignore")
            data = json.loads(raw)
            urls = set()
            for row in data[1:]:
                if len(row) >= 3:
                    urls.add(row[2])
            if urls:
                if attempt > 0:
                    log(f"  wayback: {len(urls)} URL ({attempt + 1}. denemede basarili)")
                return sorted(urls)
            # Bos dondu -> retryable (gecici bos olabilir)
            last_err = "bos yanit"
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if 400 <= e.code < 500 and e.code not in (429,):
                # Non-retryable 4xx (429 haric)
                log(f"  wayback hata: {last_err} (retry yok)")
                return []
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"

        if attempt < 2:
            _wait = 2 ** attempt  # 1, 2
            log(f"  wayback deneme {attempt + 1}/3 basarisiz ({last_err}), {_wait}s sonra tekrar...")
            time.sleep(_wait)

    log(f"  wayback hata: 3 deneme basarisiz (son: {last_err})")
    return []

def recon_nmap(host: str, log=print) -> list:
    """nmap ile port tarama (top 20 port, hizli)."""
    out = _run(["nmap", "-Pn", "-T4", "--top-ports", "20", host], timeout=60, log=log)
    findings = []
    for line in out.splitlines():
        if "/tcp" in line or "/udp" in line:
            findings.append(line.strip())
    return findings

def recon_subfinder(domain: str, log=print) -> list:
    out = _run(["subfinder", "-d", domain, "-silent", "-all"], timeout=120, log=log)
    return [l.strip() for l in out.splitlines() if l.strip()]

def recon_httpx(hosts: list, log=print) -> list:
    if not hosts:
        return []
    # httpx stdin'den okur
    try:
        p = subprocess.run(["httpx", "-silent", "-status-code", "-title", "-tech-detect"],
                           input="\n".join(hosts), capture_output=True, text=True, timeout=180)
        return [l.strip() for l in p.stdout.splitlines() if l.strip()]
    except Exception as e:
        log(f"  httpx hata: {e}")
        return []

def recon_katana(target: str, log=print, limit=200) -> list:
    out = _run(["katana", "-u", target, "-silent", "-d", "2", "-jc"], timeout=180, log=log)
    return [l.strip() for l in out.splitlines() if l.strip()][:limit]

def recon_gau(domain: str, log=print, limit=400) -> list:
    """gau (getallurls): wayback + commoncrawl + otx + urlscan — wayback'ten çok daha
    geniş URL/endpoint havuzu. Saldırı yüzeyi keşfini nuclei dışına genişletir."""
    if not domain or not shutil.which("gau"):
        return []
    out = _run(["gau", "--subs", "--threads", "5", domain], timeout=120, log=log)
    urls = [l.strip() for l in out.splitlines() if l.strip().startswith("http")]
    # tekilleştir, parametreli (?=) olanları öne al (test için değerli)
    seen, params, plain = set(), [], []
    for u in urls:
        if u in seen:
            continue
        seen.add(u)
        (params if "?" in u and "=" in u else plain).append(u)
    return (params + plain)[:limit]

def recon_nuclei(targets, log=print, severity="low,medium,high,critical",
                 timeout=600, limit=50, rate=None) -> list:
    """nuclei ile zafiyet taraması (CVE/misconfig/exposure). Canlı URL listesini
    stdin'den verir, JSONL çıktıyı ayıklar. Bug bounty'de en çok ÖDEME getiren adım.
    rate: istek/sn sınırı (nuclei -rl); None → scope.DEFAULT_RATE (program kuralını aşmamak için asla sınırsız değil).
    Dönen: [{"severity","template","name","url","type"}]."""
    if isinstance(targets, str):
        targets = [targets]
    targets = [t.strip() for t in targets if t and t.strip()]
    if not targets:
        return []
    if not shutil.which("nuclei"):
        log("  nuclei yok — atlandı (ensure_tools ile kur)")
        return []
    try:
        p = subprocess.run(
            ["nuclei", "-silent", "-jsonl", "-severity", severity, "-nc",
             "-rl", str(int(rate or DEFAULT_RATE))],
            input="\n".join(targets), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        log(f"  nuclei zaman aşımı ({timeout}s)")
        return []
    except Exception as e:
        log(f"  nuclei hata: {e}")
        return []
    out = []
    for line in p.stdout.splitlines():
        line = line.strip()
        if not line or line[0] != "{":
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        info = d.get("info") or {}
        out.append({
            "severity": (info.get("severity") or "info").lower(),
            "template": d.get("template-id") or d.get("templateID") or "",
            "name": info.get("name") or "",
            "url": d.get("matched-at") or d.get("host") or d.get("matched") or "",
            "type": d.get("type") or "",
        })
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4, "unknown": 5}
    out.sort(key=lambda x: rank.get(x["severity"], 9))
    return out[:limit]


# --- Katman 3: LLM analiz + rapor ---
def analyze_with_llm(recon: dict, client, log=print) -> dict:
    """LLM recon sonuçlarını analiz etsin, ilginç endpoint'ler + test önerisi."""
    if not client:
        return {"summary": "", "interesting": [], "next_tests": []}
    prompt = f"""Sen bir bug bounty uzmanısın. Aşağıdaki recon verilerini analiz et.

KATI KURAL: Sadece aşağıda listelenen subdomain/URL/port/tech verisine dayan. Genel güvenlik
klişeleri yazma ("eğitim ortamı olabilir", "temiz sonuç güvenli demek değildir" gibi). Eğer bir
liste boşsa (örn. subdomain yoksa) bunu "next_tests" veya "summary" içinde açıkça "veri yok" olarak
belirt, spekülasyon yapma. "interesting" ve "next_tests" içindeki her madde, aşağıdaki verilerden
en az birine (bir subdomain adı, bir URL, bir port) doğrudan referans vermeli; referanssız genel
öneri YAZMA.

Hedef: {recon.get('target')}
Subdomain'ler: {recon.get('subdomains', [])[:30]}
Wayback URL'leri (ilk 30): {recon.get('wayback', [])[:30]}
Portlar: {recon.get('ports', [])[:20]}
Tech: {recon.get('tech', {})}

Yanıtı SADECE JSON olarak ver:
{{
  "summary": "kısa analiz (1-2 cümle)",
  "interesting": ["ilginç subdomain/endpoint 1", "..."],
  "next_tests": ["önerilen test 1 (örn: /admin IDOR dene)", "..."]
}}"""
    try:
        raw = _llm_complete(client, prompt, system_prompt="Sen bir bug bounty uzmanisin. Sadece JSON dondur.")
        # JSON ayıkla
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            return json.loads(m.group(0))
    except Exception as e:
        log(f"  LLM analiz hata: {e}")
    return {"summary": "", "interesting": [], "next_tests": []}

def write_bug_report(target: str, findings: list, client, log=print, nuclei: list = None) -> str:
    """LLM HackerOne SUBMIT'e hazır rapor yazsın. Scanner bulguları + nuclei bulguları.
    nuclei kritikleri de rapora girer (para yolu: nuclei bulur → düzgün rapor → submit)."""
    nuclei = nuclei or []
    # nuclei'den düşük/bilgi seviyesini rapordan çıkar (triage'da gürültü, reddedilir)
    nuc_report = [n for n in nuclei if n.get("severity") in ("critical", "high", "medium")]
    if not client or (not findings and not nuc_report):
        return ""
    findings = findings or []
    confirmed = [f for f in findings if f.ok and getattr(f, "confidence", 0.5) >= 0.6]
    maybe = [f for f in findings if f.ok and getattr(f, "confidence", 0.5) < 0.6]
    findings_text = "\n".join(
        f"- [{f.severity}|%{int(getattr(f, 'confidence', 0.5)*100)}] {f.kind}: {f.detail}"
        for f in confirmed
    )
    if nuc_report:
        findings_text += ("\n\n(nuclei bulguları — template doğrulanmış, rapora DAHIL ET:)\n"
                          + "\n".join(
            f"- [{n['severity']}] {n.get('name') or n['template']} (template: {n['template']}) @ {n.get('url','')}"
            for n in nuc_report))
    if maybe:
        findings_text += "\n\n(Dusuk guvenli, rapora DAHIL ETME, sadece bilgi icin:)\n" + "\n".join(
            f"- [{f.severity}|%{int(getattr(f, 'confidence', 0.5)*100)}] {f.kind}: {f.detail}"
            for f in maybe
        )
    if not confirmed and not nuc_report:
        return ""
    prompt = f"""Sen bir bug bounty raporu yazıyorsun. Hedef: {target}

Bulgular:
{findings_text}

Her bulgu için HackerOne'a SUBMIT edilebilir formatta rapor yaz:
### [Severity] Title
**Severity (CVSS v3.1):** <severity> (<CVSS vektörü, örn: CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N>)
**Description:** <net, teknik>
**Steps to Reproduce:** <numaralı, tekrarlanabilir adımlar; varsa örnek istek/PoC>
**Proof / Evidence:** <kanıt: yanıt parçası, template-id, URL>
**Impact:** <saldırganın ne kazandığı — iş etkisi>
**Remediation:** <somut düzeltme>
**References:** <CVE/template-id/OWASP; nuclei template-id'sini yaz>

Sadece en kritik 3 bulgu için yaz. Türkçe açıklama, başlıklar İngilizce (HackerOne).
Spekülasyon yok; yalnız yukarıdaki bulgulara dayan."""
    try:
        return _llm_complete(client, prompt, system_prompt="Sen deneyimli bir bug bounty raporu yazarsin. HackerOne'a submit edilebilir, CVSS'li, net ve kisa yaz.")
    except Exception as e:
        log(f"  Rapor hata: {e}")
        return ""


def run_expert_mode(target: str, client, scanner, log=print) -> str:
    """Uzman modu: recon + LLM + tarama + rapor."""
    from urllib.parse import urlparse
    u = urlparse(target if "://" in target else "http://" + target)
    domain = u.netloc.split(":")[0]
    log(f"\n🔬 UZMAN MODU: {domain}")
    from agent.scope import Scope
    scope = Scope.load(domain)
    log(f"  🛡 {scope.describe()}")

    # 1) Araçları hazırla
    log("\n[1/4] Araç kontrolü...")
    tools = ensure_tools(log=log)
    log(f"  Mevcut: {[k for k,v in tools.items() if v]}")

    # 2) Recon
    log("\n[2/4] Recon başlıyor...")
    recon = {"target": target, "domain": domain, "subdomains": [], "wayback": [],
             "ports": [], "tech": {}}

    log("  crt.sh...")
    recon["subdomains"].extend(recon_crtsh(domain, log=log))

    if tools.get("subfinder"):
        log("  subfinder...")
        recon["subdomains"].extend(recon_subfinder(domain, log=log))
    recon["subdomains"] = sorted(set(recon["subdomains"]))
    recon["subdomains"], _d = scope.filter(recon["subdomains"])
    if _d:
        log(f"  🛡 kapsam dışı {len(_d)} alt alan ATLANDI (örn: {_d[:3]})")
    recon["scope_dropped"] = list(_d)

    log("  wayback...")
    recon["wayback"] = recon_wayback(domain, log=log)

    if tools.get("gau"):
        log("  gau (geniş URL havuzu)...")
        gau_urls = recon_gau(domain, log=log)
        # wayback ile birleştir, tekilleştir (sıra korunur: gau paramlı URL'leri öne alır)
        _seen = set(recon["wayback"])
        recon["wayback"].extend(u for u in gau_urls if not (u in _seen or _seen.add(u)))
        log(f"   toplam URL: {len(recon['wayback'])}")
    recon["wayback"], _dw = scope.filter(recon["wayback"])
    if _dw:
        log(f"  🛡 kapsam dışı {len(_dw)} URL elendi")

    if tools.get("nmap") and not scope.allows(domain):
        log("  🛡 nmap: ana alan kapsam dışı, atlandı")
    elif tools.get("nmap"):
        log("  nmap...")
        recon["ports"] = recon_nmap(domain, log=log)

    if tools.get("httpx") and recon["subdomains"]:
        log("  httpx...")
        recon["httpx"] = recon_httpx(recon["subdomains"][:20], log=log)

    # 2.5) nuclei — zafiyet taraması (canlı host'lar üzerinde)
    recon["nuclei"] = []
    if tools.get("nuclei"):
        # canlı URL'ler: httpx çıktısının ilk kolonu; yoksa hedefin kendisi
        live = []
        for line in recon.get("httpx", []):
            tok = line.split()
            if tok and "://" in tok[0]:
                live.append(tok[0])
        if not live:
            live = [target if "://" in target else "http://" + domain]
        live, _d2 = scope.filter(live)
        if _d2:
            log(f"  🛡 kapsam dışı {len(_d2)} canlı URL nuclei'den ATLANDI")
        if not live:
            log("  nuclei: kapsamda canlı hedef yok, atlandı")
        log(f"  nuclei ({len(live)} host)...")
        recon["nuclei"] = recon_nuclei(live[:25], log=log, rate=scope.rate_limit()) if live else []
        log(f"   nuclei bulgu: {len(recon['nuclei'])}")

    # 3) LLM analiz
    log("\n[3/4] LLM analiz...")
    analysis = analyze_with_llm(recon, client, log=log)
    log(f"  Özet: {analysis.get('summary', '-')[:100]}")
    if analysis.get("interesting"):
        log(f"  İlginç: {analysis['interesting'][:5]}")

    # 4) Tarama
    log("\n[4/4] Tarama...")
    result = scanner.run()
    found = [f for f in result.findings if f.ok]

    # 5) Rapor (scanner + nuclei bulguları birlikte)
    log("\n📝 Rapor yazılıyor...")
    report = write_bug_report(target, found, client, log=log, nuclei=recon.get("nuclei"))

    # Özet
    lines = [
        f"# Uzman Modu Raporu: {domain}",
        "",
        f"## Recon",
        f"- Subdomain: {len(recon['subdomains'])}",
        f"- Wayback URL: {len(recon['wayback'])}",
        f"- Port: {len(recon['ports'])}",
        "",
        f"## LLM Analizi",
        analysis.get("summary", "-"),
        "",
        f"## Bulgular ({len(found)})",
    ]
    _confirmed = [f for f in found if getattr(f, "confidence", 0.5) >= 0.6]
    _maybe = [f for f in found if getattr(f, "confidence", 0.5) < 0.6]
    for f in _confirmed:
        lines.append(f"- [{f.severity}|%{int(getattr(f, 'confidence', 0.5)*100)}] {f.kind}: {f.detail[:100]}")
    if _maybe:
        lines.append("")
        lines.append(f"### Olasi / dogrulanmamis ({len(_maybe)})")
        for f in _maybe:
            lines.append(f"- [{f.severity}|%{int(getattr(f, 'confidence', 0.5)*100)}] {f.kind}: {f.detail[:100]}")
    nuc = recon.get("nuclei") or []
    if nuc:
        lines.append("")
        lines.append(f"## nuclei Zafiyet Bulguları ({len(nuc)})")
        for n in nuc:
            sev = n["severity"].upper()
            lines.append(f"- [{sev}] {n['name'] or n['template']} — {n['url']}")
    if report:
        lines.extend(["", "## HackerOne Formatı Rapor", report])
    return "\n".join(lines)


def parallel_recon(domain: str, tools: dict = None, log=print,
                   timeouts: dict = None) -> dict:
    """crt.sh / wayback / nmap'i EŞZAMANLI çalıştır, her birine ayrı zaman aşımı.
    Biri takılırsa/resetlenirse diğerleri beklemez. Sıralıya göre çok daha hızlı.
    Dönen: {"subdomains", "wayback", "ports"}."""
    import concurrent.futures as _cf
    tools = tools or {}
    timeouts = timeouts or {"crtsh": 25, "wayback": 35, "nmap": 60}
    out = {"subdomains": [], "wayback": [], "ports": []}
    from agent.scope import Scope
    scope = Scope.load(domain)

    jobs = {}
    ex = _cf.ThreadPoolExecutor(max_workers=3)
    try:
        jobs["subdomains"] = (ex.submit(recon_crtsh, domain, log=lambda *a: None),
                              timeouts["crtsh"])
        jobs["wayback"] = (ex.submit(recon_wayback, domain, log=lambda *a: None),
                           timeouts["wayback"])
        if tools.get("nmap") and scope.allows(domain):
            jobs["ports"] = (ex.submit(recon_nmap, domain, log=lambda *a: None),
                             timeouts["nmap"])
        for key, (fut, to) in jobs.items():
            try:
                res = fut.result(timeout=to)
                out[key] = res or []
                log(f"   {key}: {len(out[key])}")
            except _cf.TimeoutError:
                log(f"   {key}: zaman aşımı ({to}s) — atlandı")
                fut.cancel()
            except Exception as e:
                log(f"   {key}: hata ({type(e).__name__})")
    finally:
        ex.shutdown(wait=False)
    for k in ("subdomains", "wayback"):                       # kapsam dışı bulguları ele
        out[k], _d = scope.filter(out[k])
        if _d:
            log(f"   🛡 {k}: kapsam dışı {len(_d)} öğe elendi")
    return out
