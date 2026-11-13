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
    """Mesajın sohbet mi yoksa görev mi olduğuna LLM karar verir."""
    t = text.strip()
    if not t:
        return True

    # Eğer client yoksa (test vs.) basit varsayım
    if client is None:
        return len(t) < 30

    # LLM'e sor
    prompt = f"""Kullanıcının mesajını sınıflandır.
Mesaj: "{t}"

Sadece şu iki kelimeden birini yaz:
- CHAT (selamlaşma, nasılsın, kimsin, felsefi soru, geçmişi hatırlama)
- TASK (sistem komutu, dosya arama, dizin öğrenme, analiz yapma, bug bounty)

Cevap:"""
    try:
        chunks = []
        for chunk in client.complete(prompt, task_type="chat"):
            chunks.append(chunk)
        result = "".join(chunks).strip().upper()
        if "TASK" in result:
            return False
        if "CHAT" in result:
            return True
    except Exception:
        pass

    # Hata olursa varsayılan
    return len(t) < 30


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
