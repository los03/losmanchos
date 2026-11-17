# -*- coding: utf-8 -*-
"""LLM tabanli timeout stratejisi.
Ajan hedefin durumuna gore kendi timeout'unu belirler.
"""
import time
from dataclasses import dataclass


@dataclass
class TimingPlan:
    connect_timeout: float = 5.0
    read_timeout: float = 10.0
    retry: int = 1
    total_budget: float = 30.0
    strategy: str = "normal"
    reason: str = ""


def quick_probe(target: str, agent_loop=None) -> dict:
    """Hizli on test: hedefin tepki suresini olc."""
    import socket
    from urllib.parse import urlparse

    parsed = urlparse(target if target.startswith("http") else "http://" + target)
    host = parsed.hostname or target
    port = parsed.port or (443 if parsed.scheme == "https" else 80)

    result = {
        "host": host,
        "port": port,
        "dns_ok": False,
        "tcp_ok": False,
        "tcp_ms": None,
        "http_ok": False,
        "http_ms": None,
        "http_status": None,
        "error": "",
    }

    # DNS
    try:
        t0 = time.time()
        ip = socket.gethostbyname(host)
        result["dns_ok"] = True
        result["dns_ip"] = ip
    except Exception as e:
        result["error"] = f"DNS: {e}"
        return result

    # TCP (1sn timeout - sadece olcmek icin)
    try:
        t0 = time.time()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        sock.connect((host, port))
        result["tcp_ms"] = int((time.time() - t0) * 1000)
        result["tcp_ok"] = True
        sock.close()
    except Exception as e:
        result["error"] = f"TCP: {type(e).__name__}"
        return result

    # HTTP (3sn timeout - hizli test)
    try:
        import requests
        requests.packages.urllib3.disable_warnings()
        s = requests.Session()
        s.trust_env = False
        t0 = time.time()
        url = f"{parsed.scheme}://{host}/" if parsed.scheme else f"http://{host}/"
        r = s.get(url, timeout=3, verify=False, allow_redirects=True)
        result["http_ms"] = int((time.time() - t0) * 1000)
        result["http_ok"] = True
        result["http_status"] = r.status_code
    except Exception as e:
        result["error"] = f"HTTP: {type(e).__name__}: {str(e)[:80]}"

    return result


def llm_decide_timing(probe: dict, agent_loop, task_type: str = "guvenlik testi") -> TimingPlan:
    """LLM'e sor: bu hedef icin timeout stratejisi ne olmali?"""
    default = TimingPlan()

    if not agent_loop:
        return default

    prompt = (
        "Bir guvenlik testi hedefine erisim olctuk. Sonuclar:\n"
        f"- DNS: {probe.get('dns_ok')} ({probe.get('dns_ip', '?')})\n"
        f"- TCP: {probe.get('tcp_ok')} ({probe.get('tcp_ms', '?')} ms)\n"
        f"- HTTP: {probe.get('http_ok')} (status {probe.get('http_status', '?')}, {probe.get('http_ms', '?')} ms)\n"
        f"- Hata: {probe.get('error', 'yok')}\n\n"
        "Gorev: Bu hedef icin TIMEOUT STRATEJISI belirle.\n"
        "Cevabini SADECE su formatta ver (Turkce aciklama yazma):\n\n"
        "TIMEOUT: <saniye, ondalik kabul>\n"
        "RETRY: <1-3>\n"
        "STRATEGY: <normal|hizli|sabirli|erken_cik>\n"
        "REASON: <kisa Turkce neden>\n\n"
        "Kurallar:\n"
        "- Hizli yanit (<500ms) -> TIMEOUT: 3, RETRY: 1, STRATEGY: hizli\n"
        "- Orta (500ms-2sn) -> TIMEOUT: 8, RETRY: 1, STRATEGY: normal\n"
        "- Yavas (2-5sn) -> TIMEOUT: 15, RETRY: 2, STRATEGY: sabirli\n"
        "- Cok yavas (>5sn) -> TIMEOUT: 30, RETRY: 1, STRATEGY: sabirli\n"
        "- Baglanti reset/refused -> TIMEOUT: 3, RETRY: 1, STRATEGY: erken_cik\n"
        "- DNS hatasi -> TIMEOUT: 2, RETRY: 1, STRATEGY: erken_cik\n"
        "- SSL hatasi -> TIMEOUT: 10, RETRY: 1, STRATEGY: normal"
    )

    try:
        raw = agent_loop._ask(prompt, task_type="chat")
    except Exception:
        return default

    if not raw:
        return default

    import re
    plan = TimingPlan()
    plan.reason = raw.strip()[:200]

    m = re.search(r"TIMEOUT:\s*([\d.]+)", raw)
    if m:
        plan.read_timeout = float(m.group(1))
    m = re.search(r"RETRY:\s*(\d+)", raw)
    if m:
        plan.retry = int(m.group(1))
    m = re.search(r"STRATEGY:\s*(\w+)", raw)
    if m:
        plan.strategy = m.group(1).lower()

    # Baglanti icin read'in yarisi (en az 2sn)
    plan.connect_timeout = max(2.0, plan.read_timeout / 2)
    # Toplam butce: timeout * retry * 2 (guvenlik testleri icin)
    plan.total_budget = plan.read_timeout * max(1, plan.retry) * 2

    return plan


def plan_from_probe(probe: dict, agent_loop=None) -> TimingPlan:
    """Tek fonksiyon: probe -> LLM -> plan."""
    return llm_decide_timing(probe, agent_loop)


def format_plan(plan: TimingPlan) -> str:
    return (
        f"⏱  Strateji: {plan.strategy} | "
        f"timeout={plan.read_timeout}s | retry={plan.retry} | "
        f"butce={plan.total_budget}s\n"
        f"   Neden: {plan.reason[:120]}"
    )
