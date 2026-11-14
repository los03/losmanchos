"""Evrim niyeti tespiti — LLM'e sorar, kalıp kullanmaz."""

import logging
from typing import Optional

log = logging.getLogger("los.evo_intent")

_CLASSIFY_PROMPT = """Kullanıcının mesajını sınıflandır.

Mesaj: "{message}"

Soru: Kullanıcı SENİN KENDİ KODUNU değiştirmeni mi istiyor?
Yani: senin kaynak dosyalarını okumak, analiz etmek, iyileştirmek,
düzenlemek, yeni özellik eklemek, hata düzeltmek, refactor yapmak?

Örnekler:
- "kendini evrimleştir" → EVOLUTION
- "kendi kodunu analiz et" → EVOLUTION
- "kaynak kodunu incele, ne iyileştirilebilir öner" → EVOLUTION
- "kendi dosyalarına bak, geliştir" → EVOLUTION
- "parser.py'ye SELAM etiketi ekle" → EVOLUTION
- "ajan kodunu refactor et" → EVOLUTION
- "merhaba nasılsın" → NO
- "ls -la çalıştır" → NO
- "APK analiz et" → NO (bu kullanıcının dosyası, senin kodun değil)
- "youtube video indir" → NO
- "bir web sitesi yap" → NO
- "kendini kapat" → NO (bu evrim değil, kontrol)

SADECE iki kelimeden birini yaz:
EVOLUTION veya NO

Cevap:"""


def is_evolution_request(text: str, client=None) -> bool:
    """LLM'e sor — kalıp yok."""
    if not text or len(text.strip()) < 5:
        return False

    # Client yoksa import et
    if client is None:
        try:
            from agent.client import DeepSeekClient
            client = DeepSeekClient()
        except Exception as e:
            log.warning(f"Client oluşturulamadı: {e}")
            return False

    try:
        chunks = []
        for chunk in client.complete(
            _CLASSIFY_PROMPT.format(message=text),
            task_type="chat",
        ):
            chunks.append(chunk)
        result = "".join(chunks).strip().upper()
        log.info(f"Evo intent: {text[:60]} → {result[:40]}")
        if "EVOLUTION" in result:
            return True
        if "NO" in result:
            return False
        # Belirsizse False (güvenli taraf)
        return False
    except Exception as e:
        log.warning(f"Evo intent hatası: {e}")
        return False
