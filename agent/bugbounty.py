"""Bug bounty odaklı analiz — web, api, android, recon."""

import re
from dataclasses import dataclass, field
from typing import List, Optional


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
