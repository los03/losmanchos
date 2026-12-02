"""LLM tabanlı analiz — sabit kategori yok, her seferinde yorum."""

import json
import logging
import re
from dataclasses import dataclass, field
from typing import List

from agent.client import DeepSeekClient
from agent.bugbounty import is_bugbounty_message, build_context, format_context as bb_format

log = logging.getLogger("los.analyzer")


ANALYZE_PROMPT = """Kullanıcının isteğini analiz et. JSON formatında yaz.

İstek: {request}
Dosya: {file_path}
Çalışma dizini (cwd): {cwd}

JSON şeması:
{{
  "goal": "kullanıcının gerçek hedefi (1 cümle)",
  "domain": "hangi alan (web_recon/web_vuln/api_test/apk/file/system/genel)",
  "quick_checks": [
    "hızlı kontrol komutu 1 (maksimum 10 saniye)",
    "hızlı kontrol komutu 2"
  ],
  "strategy": "genel yaklaşım (1-2 cümle)",
  "risks": ["risk 1", "risk 2"]
}}

Kurallar:
- **ARAÇLARI SEN SEÇ:** Sana verilmiş bir araç listesi YOK. İhtiyacın olan araçları (nmap, subfinder, nuclei, curl, python3 vb.) kendin belirle. Hangi aracın kurulu olup olmadığını düşünme, sadece stratejini yaz.
- quick_checks: en fazla 3 komut, her biri 10 saniyede bitmeli. Sadece kurulu olma ihtimali yüksek araçları kullan (dig, curl, python3).
- Dosya yolu MUTLAK olsun (/sdcard/... gibi).
- `adb` komutları YASAK (Termux'ta çalışmaz).
- `find /` YASAK (çok yavaş).
- Kullanıcı zafiyet testi istiyorsa, plan adımlarını "Pasif keşif" yerine "Hedef Analizi ve Test" odaklı kur.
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


def analyze(client: DeepSeekClient, request: str, file_path: str = "") -> Analysis:
    """LLM'e sor, analiz al."""
    if not file_path:
        file_path = extract_file_path(request) or "(belirtilmedi)"

    # Bug bounty kontrolü
    bb_context = build_context(request) if is_bugbounty_message(request) else None
    bb_info = ""
    if bb_context:
        bb_info = f"\n## BUG BOUNTY\n{bb_format(bb_context)}\n"

    # Dosya var mı kontrol et
    if file_path and file_path != "(belirtilmedi)":
        from pathlib import Path as P
        fp = P(file_path)
        if not fp.exists():
            # Dosyayı bulmak için hedefli arama
            name = fp.name
            file_path = f"(dosya bulunamadı: {name})"

    try:
        chunks = []
        try:
            from config import CONFIG as _C
            _cwd = str(_C.work_dir)
        except Exception:
            _cwd = "(bilinmiyor)"
        prompt = ANALYZE_PROMPT.format(request=request, file_path=file_path, cwd=_cwd)
        if bb_info:
            prompt = prompt + bb_info
        for chunk in client.complete(prompt, task_type="reasoner"):
            chunks.append(chunk)
        text = "".join(chunks)

        # Bos ise chat ile tekrar dene (reasoner bazen bos doner)
        if not text.strip():
            chunks = []
            try:
                for chunk in client.complete(prompt, task_type="chat"):
                    chunks.append(chunk)
                text = "".join(chunks)
            except Exception:
                pass

        # JSON çıkar — akilli yöntem (intent.py'deki _extract_json)
        # LLM bazen "aciklama + JSON" yazar; _extract_json dengeli parantez arar.
        try:
            from agent.intent import _extract_json
            data = _extract_json(text)
        except Exception as e:
            log.warning(f"Analiz JSON çıkmadı: {e}")
            return Analysis()
        # find / yasak
        checks = []
        slow_cmds = ["find /", "find /sdcard", "du -sh /sdcard", "du -sh /",
                     "nmap ", "sqlmap ", "gobuster ", "ffuf ", "dirb "]
        import re as _re
        for c in data.get("quick_checks", []):
            if any(s in c for s in slow_cmds):
                continue  # cok yavas
            # __version__ print'lerini kaldir (qrcode gibi paketlerde yok)
            c = _re.sub(r';?\s*print\([^)]*__version__[^)]*\)', '', c)
            c = c.strip()
            if c:
                checks.append(c)
        return Analysis(
            goal=data.get("goal", ""),
            domain=data.get("domain", "genel"),
            quick_checks=checks[:3],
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


def extract_file_path(message: str) -> str:
    """Mesajdan dosya yolunu çıkar."""
    import re

    # 1. Tırnak içinde ara (en güvenilir)
    m = re.search(r'["\']([^"\']+\.\w{2,4})["\']', message)
    if m:
        return m.group(1).strip()

    # 2. / ile başlayan, boşluklu yol (ör: /sdcard/Download/los_work/ signed_muzz.apk)
    #    Pattern: / ile başlar, .apk/.zip/... ile biter, arada boşluk olabilir
    m = re.search(
        r'(/[\w/\-\.]+(?:\s+[\w\-\.]+)*\.[a-zA-Z]{2,4})',
        message
    )
    if m:
        path = m.group(1).strip()
        # Boşlukları temizle (yol içinde boşluk olmasın)
        # Ama eğer dosya adında boşluk varsa koru
        # Basitçe: son /'a kadar dizin, sonrası dosya
        if " " in path:
            # /sdcard/Download/los_work/ signed_muzz.apk
            # → /sdcard/Download/los_work/signed_muzz.apk
            parts = path.rsplit("/", 1)
            if len(parts) == 2:
                path = parts[0] + "/" + parts[1].replace(" ", "")
        return path

    # 3. Sadece dosya adı (yol yok)
    m = re.search(r'([\w\-\.]+\.[a-zA-Z]{2,4})', message)
    if m:
        return m.group(1)

    return ""

