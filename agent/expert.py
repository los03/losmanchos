"""LLM'den alan uzmanligi al — ezber yok."""

import json
import re
from typing import Optional


def _extract_json(text: str) -> Optional[dict]:
    try:
        return json.loads(text)
    except Exception:
        pass
    m = re.search(r"```(?:json)?\s*\n(.*?)```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return None


def get_expertise(task: str, llm_client, force_domain: Optional[str] = None) -> dict:
    """LLM'e sor: bu gorev hangi alan, metodoloji ne, araclar ne, ne aranir?"""
    hint = f"\nAlan: {force_domain}" if force_domain else ""

    prompt = f"""Kullanici gorevi: {task}{hint}

Bu gorevi yerine getirmek icin gereken uzmanligi cikar.
SADECE su JSON formatinda dondur:

{{
  "domain": "alan_adi (bug_bounty, security, web_dev, data_science, tip, hukuk, resim, yazilim, vs.)",
  "methodology": [
    "adim 1: somut eylem",
    "adim 2: ..."
  ],
  "tools": ["arac1", "arac2"],
  "checklist": [
    "kontrol maddesi 1 (olculebilir)",
    "kontrol maddesi 2"
  ],
  "success_criteria": "tek cumle, net basari kriteri",
  "pitfalls": [
    "sik yapilan hata 1",
    "sik yapilan hata 2"
  ]
}}

Baska aciklama yazma, sadece JSON dondur."""

    try:
        chunks = []
        for chunk in llm_client.complete(prompt, task_type="chat"):
            chunks.append(chunk)
        raw = "".join(chunks).strip()
    except Exception as e:
        return _fallback(e)

    data = _extract_json(raw)
    if not data:
        return _fallback(f"JSON parse basarisiz: {raw[:200]}")

    return {
        "domain": data.get("domain", "genel"),
        "methodology": data.get("methodology", []) or [],
        "tools": data.get("tools", []) or [],
        "checklist": data.get("checklist", []) or [],
        "success_criteria": data.get("success_criteria", "Gorev tamamlandi"),
        "pitfalls": data.get("pitfalls", []) or [],
    }


# ═══ Alan bazlı uyarılar ═══
_DOMAIN_WARNINGS = {
    "tıp": "⚠️ Bu bilgi tıbbi tavsiye değildir. Doktora danışın.",
    "tip": "⚠️ Bu bilgi tıbbi tavsiye değildir. Doktora danışın.",
    "hukuk": "⚠️ Bu hukuki tavsiye değildir. Avukata danışın.",
    "finans": "⚠️ Yatırım tavsiyesi değildir. Kendi araştırmanızı yapın.",
    "güvenlik": "⚠️ Sadece izinli hedeflerde test yapın.",
    "guvenlik": "⚠️ Sadece izinli hedeflerde test yapın.",
    "sağlık": "⚠️ Bu bilgi tıbbi tavsiye değildir. Doktora danışın.",
    "saglik": "⚠️ Bu bilgi tıbbi tavsiye değildir. Doktora danışın.",
}

def _domain_warning(domain: str) -> str:
    d = (domain or "").lower()
    for k, v in _DOMAIN_WARNINGS.items():
        if k in d:
            return v
    return ""

def format_expertise(exp: dict) -> str:
    """Uzmanlik prompt'a eklenecek metne donustur."""
    _warn = _domain_warning(exp.get("domain", ""))
    _warn_line = (f"\n{_warn}\n" if _warn else "")

    lines = [f"## ALAN: {exp['domain'].upper()}", ""]
    if _warn_line:
        lines.append(_warn_line.strip())
        lines.append("")
    lines.append("### METODOLOJI (ZORUNLU)")
    for i, step in enumerate(exp.get("methodology", []), 1):
        lines.append(f"  {i}. {step}")
    if exp.get("tools"):
        lines.append("")
        lines.append("### ARACLAR")
        lines.append("  " + ", ".join(exp["tools"]))
    if exp.get("checklist"):
        lines.append("")
        lines.append("### KONTROL LISTESI")
        for item in exp["checklist"]:
            lines.append(f"  - [ ] {item}")
    if exp.get("success_criteria"):
        lines.append("")
        lines.append(f"### BASARI KRITERI")
        lines.append(f"  {exp['success_criteria']}")
    if exp.get("pitfalls"):
        lines.append("")
        lines.append("### SIK HATALAR (KACIN)")
        for p in exp["pitfalls"]:
            lines.append(f"  - {p}")
    return "\n".join(lines)


def _fallback(reason) -> dict:
    return {
        "domain": "genel",
        "methodology": ["Gorevi anla", "Plan yap", "Uygula", "Dogrula"],
        "tools": [],
        "checklist": ["Gorev tamamlandi mi?", "Sonuc dogrulandi mi?"],
        "success_criteria": "Kullanici istegi karsilandi",
        "pitfalls": ["Acele etmek", "Dogrulamadan bitirmek"],
        "_fallback_reason": str(reason),
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Kullanim: python agent/expert.py 'bug bounty yap'")
        sys.exit(1)
    class MockClient:
        def complete(self, prompt, task_type="chat"):
            yield '{"domain": "bug_bounty", "methodology": ["Recon", "Scan", "Exploit", "Report"], "tools": ["subfinder", "nmap"], "checklist": ["Subdomain bulundu mu?"], "success_criteria": "Zafiyet bulundu", "pitfalls": ["Otomatik araclara guvenmek"]}'
    exp = get_expertise(sys.argv[1], MockClient())
    print(format_expertise(exp))
