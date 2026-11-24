import re
import logging
from typing import Optional

from agent.client import DeepSeekClient

log = logging.getLogger("los.reflector")


REFLECT_PROMPT = """Bir komut çalıştırıldı. Sonucu değerlendir.

Komut: {command}
Çıktı:
{output}

Değerlendir:
1. Başarılı mı? (EVET/HAYIR)
2. Neden? (1 cümle)
3. Sonraki adım ne olmalı? (1 cümle)

Sadece bu 3 satırı yaz. Başka bir şey yazma."""


def reflect_on_failure(client: DeepSeekClient, command: str, output: str) -> Optional[str]:
    """Hata sonrası yansıma — sonraki adım önerisi döner."""
    try:
        chunks = []
        for chunk in client.complete(
            REFLECT_PROMPT.format(command=command, output=output[:2000])
        ):
            chunks.append(chunk)
        text = "".join(chunks).strip()
        # Sonraki adımı çıkar
        for line in text.split("\n"):
            if "sonraki" in line.lower() or "3." in line:
                return _clean_reflect(line.strip())
        return _clean_reflect(text[:200]) if text else None
    except Exception as e:
        log.warning(f"Yansıma hatası: {e}")
        return None


CRITIQUE_PROMPT = """Bir komut başarıyla çalıştı. Ama gerçekten işe yaradı mı?

Komut: {command}
Çıktı:
{output}

Sorular:
1. Beklenen sonuç gerçekleşti mi?
2. Doğrulamak için hangi komut çalıştırılmalı?

Sadece doğrulama komutunu yaz (```bash bloğu içinde), veya "GEREK_YOK" yaz."""


def self_critique(client: DeepSeekClient, command: str, output: str) -> Optional[str]:
    """Başarılı komut sonrası doğrulama komutu öner."""
    try:
        chunks = []
        for chunk in client.complete(
            CRITIQUE_PROMPT.format(command=command, output=output[:2000])
        ):
            chunks.append(chunk)           # BUG düzeltmesi: parça eklenmiyordu,
        text = "".join(chunks).strip()     # text hep boş kalıp fonksiyon hep None dönüyordu
        if "GEREK_YOK" in text.upper():
            return None
        m = re.search(r"```(?:bash|sh)?\s*\n(.*?)```", text, re.DOTALL)
        if m:
            return m.group(1).strip()
        return None
    except Exception as e:
        log.warning(f"Self-critique hatası: {e}")
        return None


import re as _re

_REFLECT_TAIL = _re.compile(
    r'\s*(?:FINISHED|\[END\]|<END>|DONE\b|\[DONE\]).*$',
    _re.IGNORECASE | _re.DOTALL,
)


def _clean_reflect(text: str) -> str:
    if not text:
        return text
    return _REFLECT_TAIL.sub('', text.strip()).strip()
