import logging
import re
from typing import List, Optional

from agent.client import DeepSeekClient

log = logging.getLogger("los.planner")

# Sohbet kelimeleri (hızlı yerel kontrol)
CHAT_KEYWORDS = re.compile(
    r'\b(selam|merhaba|hey|hi|hello|naber|nasılsın|nasilsin|'
    r'teşekkür|tesekkur|sağol|sagol|tamam|ok|peki|anladım|anladim|'
    r'kimsin|adın|adin|ismin|ne yapabilirsin|yardım|yardim|'
    r'naber|nbr|slm|selamlar|günaydın|gunaydin|iyi akşamlar|'
    r'iyi geceler|hoşçakal|görüşürüz|gorusuruz|hatırlıyor|hatirliyor|'
    r'ne yapıyorsun|ne yapiyorsun|ne haber)\b',
    re.IGNORECASE,
)

def is_chat_message(text: str, client: Optional[DeepSeekClient] = None) -> bool:
    """
    Mesaj sohbet mi, görev mi?
    LLM'e sormaz, doğrudan yerel regex ile karar verir (hızlıdır).
    """
    t = text.strip()
    if not t:
        return True

    # 1. Komut/Görev kelimeleri içeriyorsa -> GÖREV
    task_keywords = re.compile(
        r'\b(çalıştır|calistir|yap|oluştur|olustur|sil|kopyala|taşı|tasi|indir|kur|'
        r'aç|ac|kapat|göster|goster|bul|yükle|yukle|yaz|düzenle|duzenle|'
        r'ekle|değiştir|degistir|güncelle|guncelle|temizle|başlat|baslat|'
        r'durdur|izle|kontrol|listele|tara|keşfet|kesfet|analiz|ara)\b',
        re.IGNORECASE
    )
    if task_keywords.search(t):
        return False

    # 2. Dosya yolu, uzantı veya kod bloğu varsa -> GÖREV
    if any(c in t for c in ("/", "```", ".apk", ".py", ".sh", ".txt", ".json", ".md", ".exe", ".zip")):
        return False

    # 3. Sohbet kelimesi geçiyorsa -> SOHBET
    if CHAT_KEYWORDS.search(t.lower()):
        return True

    # 4. Çok kısa mesajlar (30 karakterden az) -> SOHBET
    if len(t) < 30:
        return True

    # 5. Uzun ve komut kelimesi yok -> GÖREV (Analiz edilsin)
    return False


def generate_plan(client: DeepSeekClient, request: str) -> List[str]:
    """Görevi 2-4 ana adıma böl."""
    prompt = (
        "Görevi 2-4 ANA adıma böl. SADECE numaralı liste yaz:\n"
        "1. adım\n2. adım\n\n"
        "KURAL: Her adım tek bir eylem. Dosya yolu/komut yazma.\n"
        "KURAL: 'komut çalıştır', 'ortamı hazırla' gibi içi boş adımlar YASAK.\n\n"
        f"Görev: {request}"
    )

    try:
        chunks = []
        for chunk in client.complete(prompt, task_type="plan"):
            chunks.append(chunk)
        text = "".join(chunks).strip()

        # FINISHED temizle
        text = re.sub(r'\s*(?:FINISHED|\[END\]|<END>|DONE\b).*$', '', text, flags=re.IGNORECASE | re.DOTALL)

        steps = []
        for line in text.split("\n"):
            line = line.strip()
            m = re.match(r'^\d+[.)]\s*(.+)$', line)
            if m:
                step = m.group(1).strip()
                step = re.sub(r'\s*(?:FINISHED|\[END\]|<END>).*$', '', step, flags=re.IGNORECASE)
                if step:
                    steps.append(step)
        return steps[:10]
    except Exception as e:
        log.warning(f"Plan üretilemedi: {e}")
        return []
