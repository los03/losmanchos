"""LLM tabanlı analiz — sabit kategori yok, her seferinde yorum."""

import json
import logging
import re
from dataclasses import dataclass, field
from typing import List

from agent.client import DeepSeekClient

log = logging.getLogger("los.analyzer")


ANALYZE_PROMPT = """Kullanıcının isteğini analiz et. JSON formatında yaz.

İstek: {request}

JSON şeması:
{{
  "goal": "kullanıcının gerçek hedefi (1 cümle)",
  "domain": "hangi alan (apk/network/python/file/system/git/media/genel)",
  "quick_checks": [
    "hızlı kontrol komutu 1 (maksimum 10 saniye)",
    "hızlı kontrol komutu 2"
  ],
  "strategy": "genel yaklaşım (1-2 cümle)",
  "risks": ["risk 1", "risk 2"],
  "next_if_ok": "kontroller başarılıysa sonraki adım",
  "next_if_fail": "kontroller başarısızsa sonraki adım"
}}

Kurallar:
- quick_checks: en fazla 3 komut, her biri 10 saniyede bitmeli
- Tüm dosyayı/dizini tarama, hedefli ol
- Belirsizse boş bırak, uydurma
"""


@dataclass
class Analysis:
    goal: str = ""
    domain: str = "genel"
    quick_checks: List[str] = field(default_factory=list)
    strategy: str = ""
    risks: List[str] = field(default_factory=list)
    next_if_ok: str = ""
    next_if_fail: str = ""

    def is_valid(self) -> bool:
        return bool(self.goal)


def analyze(client: DeepSeekClient, request: str) -> Analysis:
    """LLM'e sor, analiz al."""
    try:
        chunks = []
        for chunk in client.complete(
            ANALYZE_PROMPT.format(request=request),
            task_type="reasoner",  # Akıllı model
        ):
            chunks.append(chunk)
        text = "".join(chunks)

        # JSON çıkar
        m = re.search(r'\{.*\}', text, re.DOTALL)
        if not m:
            log.warning("Analiz JSON çıkmadı")
            return Analysis()

        data = json.loads(m.group(0))
        return Analysis(
            goal=data.get("goal", ""),
            domain=data.get("domain", "genel"),
            quick_checks=data.get("quick_checks", [])[:3],
            strategy=data.get("strategy", ""),
            risks=data.get("risks", []),
            next_if_ok=data.get("next_if_ok", ""),
            next_if_fail=data.get("next_if_fail", ""),
        )
    except Exception as e:
        log.warning(f"Analiz hatası: {e}")
        return Analysis()


def format_analysis(a: Analysis) -> str:
    """Analizi okunabilir formatta döndür."""
    if not a.is_valid():
        return ""

    lines = [f"🎯 Hedef: {a.goal}"]
    if a.domain and a.domain != "genel":
        lines.append(f"   Alan: {a.domain}")
    if a.strategy:
        lines.append(f"   Strateji: {a.strategy}")
    if a.risks:
        lines.append(f"   ⚠ Riskler: {', '.join(a.risks[:3])}")
    return "\n".join(lines)
