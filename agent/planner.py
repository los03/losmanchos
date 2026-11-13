import logging
import re
from typing import List, Optional

from agent.client import DeepSeekClient

log = logging.getLogger("los.planner")


# ═══════════════════════════════════════════════════════════
# LLM tabanlı sınıflandırma — sabit liste YOK
# ═══════════════════════════════════════════════════════════
CLASSIFY_PROMPT = """Kullanıcının mesajını sınıflandır.

Mesaj: {message}

SADECE şu iki kelimeden birini yaz:
- CHAT (sohbet, selamlaşma, teşekkür, kimlik sorusu)
- TASK (bir iş, komut, dosya işlemi, sistem bilgisi, analiz)

Kurallar:
- "hangi dizindesin", "pwd", "dosya listele" → TASK
- "selam", "nasılsın", "kimsin", "teşekkür" → CHAT
- "logları temizle", "apk modla" → TASK
- "neden böyle" → CHAT
- "neden çalışmıyor" → TASK
"""


def is_chat_message(text: str, client: Optional[DeepSeekClient] = None) -> bool:
    """
    Mesaj sohbet mi, görev mi?
    Eğer client verilmişse LLM'e sorar.
    Verilmemişse basit heuristic kullanır (fallback).
    """
    text = text.strip()
    if not text:
        return True

    # LLM varsa sor
    if client is not None:
        try:
            chunks = []
            for chunk in client.complete(
                CLASSIFY_PROMPT.format(message=text),
                task_type="chat",  # Hızlı model yeterli
            ):
                chunks.append(chunk)
            result = "".join(chunks).strip().upper()
            if "TASK" in result:
                return False
            if "CHAT" in result:
                return True
        except Exception as e:
            log.warning(f"LLM sınıflandırma hatası: {e}")
            # Fallback'e düş

    # Fallback: basit heuristic
    return _simple_heuristic(text)


def _simple_heuristic(text: str) -> bool:
    """LLM yoksa basit kural."""
    text = text.strip()
    if not text:
        return True

    # Çok kısa + selamlaşma
    chat_kw = re.compile(
        r'^(selam|merhaba|hey|hi|hello|naber|nasılsın|nasilsin|'
        r'teşekkür|tesekkur|sağol|sagol|tamam|ok|peki|'
        r'kimsin|adın|adin|ismin|yardım|yardim)\b',
        re.IGNORECASE,
    )
    if len(text) < 50 and chat_kw.search(text):
        return True

    # Komut göstergeleri
    task_kw = re.compile(
        r'(çalıştır|calistir|yap|oluştur|olustur|sil|kopyala|taşı|tasi|'
        r'indir|kur|aç|ac|kapat|göster|goster|bul|yükle|yukle|'
        r'yaz|düzenle|duzenle|ekle|değiştir|degistir|güncelle|guncelle|'
        r'temizle|başlat|baslat|durdur|izle|kontrol|listele|'
        r'hangi|nerede|nerde|dizin|klasör|dosya|boyut|tarih|sürüm|versiyon)',
        re.IGNORECASE,
    )
    if task_kw.search(text):
        return False

    # Dosya uzantısı, path, kod bloğu
    if any(c in text for c in ("/", "```", ".apk", ".py", ".sh", ".txt", ".json", ".md")):
        return False

    # Uzun mesaj → görev olabilir
    if len(text) > 60:
        return False

    return True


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
