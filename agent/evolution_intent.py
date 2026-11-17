"""Evrim niyeti tespiti — LLM'e sorar, kalıp kullanmaz."""

import logging
from typing import Optional

log = logging.getLogger("los.evo_intent")

_CLASSIFY_PROMPT = """Kullanıcının mesajını sınıflandır.

Mesaj: "{message}"

TEMEL SORU:
Kullanıcı bu isteği yerine getirmek için SENİN KODUNU YAZMANI/DEĞİŞTİRMENİ mi istiyor,
yoksa MEVCUT YETENEKLERİNLE bir iş yapmanı mı istiyor?

AYRIM:
- "X yap" → mevcut yeteneklerle yapılır → NO
- "X yapma özelliği ekle" / "X için kod yaz" / "kendini geliştir" → kod değişikliği → EVOLUTION

ÖRNEKLER (kod değişikliği):
- "kendini evrimleştir" → EVOLUTION
- "kendi kodunu analiz et, iyileştir" → EVOLUTION
- "parser.py'ye SELAM etiketi ekle" → EVOLUTION
- "ajan kodunu refactor et" → EVOLUTION
- "görsel gösterme özelliği ekle" → EVOLUTION
- "yeni bir araç yaz: hava durumu" → EVOLUTION

ÖRNEKLER (kod değişikliği DEĞİL):
- "barış manço resmi göster" → NO (mevcut show_image.py ile yapılır)
- "internetten resim indir" → NO (mevcut curl/araçlarla yapılır)
- "merhaba nasılsın" → NO (sohbet)
- "ls -la çalıştır" → NO (mevcut komut)
- "APK analiz et" → NO (mevcut araçlarla)
- "youtube video indir" → NO (mevcut araçlarla)
- "bir web sitesi yap" → NO (kod yazma değil, dosya oluşturma)
- "kendini kapat" → NO (kontrol)

KRİTİK: "X göster", "X indir", "X çalıştır", "X tara" gibi FİİL + NESNE istekleri
mevcut yeteneklerle yapılır. Bunlar ASLA EVOLUTION değil.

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
