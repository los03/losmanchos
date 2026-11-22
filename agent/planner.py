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

def is_chat_message(text: str, client=None) -> bool:
    t = text.strip()
    if not t:
        return True

    # 1. KESİN GÖREV KELİMELERİ (en yüksek öncelik)
    task_keywords = re.compile(
        r'\b(çalıştır|calistir|tara|keşfet|kesfet|analiz|bul|açık|acik|'
        r'test|zafiyet|yükle|yukle|kur|sil|kopyala|göster|goster|liste|'
        r'pwd|ls|cd|cat|grep|find|nmap|sqlmap|nuclei|subfinder)\b',
        re.IGNORECASE
    )
    if task_keywords.search(t):
        return False  # GÖREV

    # 2. SORU KELİMELERİ (sohbet)
    question_keywords = re.compile(
        r'\b(nedir|nasıl|nasil|kim|hangi|niçin|nicin|ne işe yarar|'
        r'ne iyi gelir|anlat|açıkla|acikla|öğret|ogret)\b',
        re.IGNORECASE
    )
    if question_keywords.search(t):
        return True  # SOHBET

    # 3. Dosya yolu/uzantısı varsa GÖREV
    if any(c in t for c in ("/", "```", ".apk", ".py", ".sh", ".txt", ".json")):
        return False

    # 4. Çok kısaysa SOHBET
    if len(t) < 30:
        return True

    # 5. Geri kalan her şey GÖREV (analiz etsin)
    return False


def generate_plan(client: DeepSeekClient, request: str) -> List[str]:
    """Görevi 2-4 ana adıma böl."""
    prompt = (
        "Görevi 2-4 ANA adıma böl. SADECE numaralı liste yaz:\n"
        "1. adım\n2. adım\n\n"
        "KURAL: Her adım tek bir eylem. Dosya yolu/komut yazma.\n"
        "KURAL: 'komut çalıştır', 'ortamı hazırla' gibi içi boş adımlar YASAK.\n"
        "KURAL: Her dosya/öğe için AYRI adım YAZMA. Örneğin 'ilk dosyayı belirle', 'ikinci dosyayı belirle' YASAK. Bunun yerine 'tüm dosyaları listele' gibi TEK adım yaz.\n"
        "KURAL: En fazla 4 adım. Tek adım da yeterliyse tek adım yaz.\n\n"
        f"Görev: {request}"
    )

    try:
        chunks = []
        from agent.purpose import purpose
        with purpose("plan_steps"):
            for chunk in client.complete(prompt, task_type="chat"):
                chunks.append(chunk)
        text = "".join(chunks).strip()

        # Bos ise reasoner ile tekrar dene
        if not text:
            chunks = []
            try:
                for chunk in client.complete(prompt, task_type="reasoner"):
                    chunks.append(chunk)
                text = "".join(chunks).strip()
            except Exception:
                pass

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

        # Ayni/benzer adimlari tekillestir
        seen = set()
        unique = []
        for s in steps:
            key = s.lower().strip().rstrip(".?!")
            if key in seen:
                continue
            is_subset = False
            for u in unique:
                u_low = u.lower()
                if key in u_low or u_low in key:
                    is_subset = True
                    break
            if is_subset:
                continue
            seen.add(key)
            unique.append(s)

        return unique[:3]  # max 3 adim (fazlasi LLM'i yoruyor)
    except Exception as e:
        log.warning(f"Plan üretilemedi: {e}")
        return []
