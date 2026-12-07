"""Bug bounty domain eklentisi.

Bu dosya, mevcut scanner.py ve bugbounty.py'yi yeni motora baglar.
Muhakemeli testler (XSS/SQLi) artik burada DEGIL, method.py'de calisir.
Burada sadece BAGIMSIZ testler (headers, cors, tech, ...) ve recon var.
"""

from typing import Optional


def register(registry):
    """DomainRegistry'ye 'security' adiyla kayit."""
    import sys
    registry.register("security", sys.modules[__name__])


# ─── Recon (mevcut bugbounty.py'den) ─────────────────────────
def recon(target: str, client=None, log=print) -> dict:
    """crt.sh + wayback + nmap recon (mevcut bugbounty.py'yi sarar)."""
    try:
        from agent.bugbounty import (
            recon_crtsh, recon_wayback, recon_nmap,
            detect_tools, analyze_with_llm,
        )
    except Exception as e:
        log(f"bugbounty modulu yuklenemedi: {e}")
        return {"target": target, "subdomains": [], "wayback": [], "ports": []}

    from urllib.parse import urlparse
    u = urlparse(target if "://" in target else "http://" + target)
    domain = u.netloc.split(":")[0] or target

    tools = detect_tools()
    out = {"target": target, "domain": domain,
           "subdomains": [], "wayback": [], "ports": []}
    from agent.scope import Scope
    scope = Scope.load(domain)

    try:
        out["subdomains"] = recon_crtsh(domain, log=log)
        log(f"  crt.sh: {len(out['subdomains'])} subdomain")
    except Exception as e:
        log(f"  crt.sh hata: {e}")

    try:
        out["wayback"] = recon_wayback(domain, log=log)  # limit=None -> sinirsiz
        log(f"  wayback: {len(out['wayback'])} URL")
    except Exception as e:
        log(f"  wayback hata: {e}")

    for _k in ("subdomains", "wayback"):                       # kapsam dışını ele (aktif araçlara gitmesin)
        out[_k], _d = scope.filter(out[_k])
        if _d:
            log(f"  🛡 {_k}: kapsam dışı {len(_d)} öğe elendi")

    if tools.get("nmap") and scope.allows(domain):
        try:
            out["ports"] = recon_nmap(domain, log=log)
            log(f"  nmap: {len(out['ports'])} port")
        except Exception as e:
            log(f"  nmap hata: {e}")

    if client:
        try:
            out["llm_analysis"] = analyze_with_llm(out, client, log=log)
        except Exception as e:
            log(f"  LLM analiz hata: {e}")

    return out


# ─── Bagimsiz testler (mevcut scanner.py'den, LISTE DEGIL) ───
def independent_scan(target: str, kinds: list, client=None, log=print):
    """headers, cors, tech, jwt, ratelimit gibi MUHAKEME GEREKTIRMEYEN testler.

    XSS/SQLi gibi muhakemeli testler BURADA DEGIL — method.py'de.
    """
    try:
        from agent.scanner import ParallelScanner
    except Exception as e:
        log(f"scanner yuklenemedi: {e}")
        return None

    # Sadece bagimsiz turleri calistir
    allowed = {"headers", "cors", "tech", "jwt", "ratelimit"}
    safe_kinds = [k for k in kinds if k in allowed]
    if not safe_kinds:
        log("Bagimsiz test yok, atlaniyor")
        return None

    log(f"Bagimsiz testler: {safe_kinds}")
    s = ParallelScanner(target, timeout=8, max_workers=6)
    return s.run(kinds=safe_kinds, show_progress=False)


# ─── Bagimsiz testlerin özeti ───────────────────────────────
def format_findings(scan_result) -> str:
    if not scan_result or not getattr(scan_result, "findings", None):
        return "(bagimsiz test bulgusu yok)"
    lines = []
    for f in scan_result.findings:
        mark = "✓" if getattr(f, "ok", False) else "·"
        sev = f" [{getattr(f, 'severity', 'info')}]" if getattr(f, "ok", False) else ""
        lines.append(f"{mark}{sev} {getattr(f, 'kind', '?')}: {getattr(f, 'detail', '')[:120]}")
    return "\n".join(lines)
