import logging
import re
from typing import List

from agent.client import DeepSeekClient

log = logging.getLogger("los.planner")


CHAT_KEYWORDS = re.compile(
    r'\b(selam|merhaba|hey|hi|hello|naber|nasılsın|nasilsin|'
    r'teşekkür|tesekkur|sağol|sagol|tamam|ok|peki|anladım|anladim|'
    r'kimsin|adın|adin|ismin|ne yapabilirsin|yardım|yardim|'
    r'naber|nbr|slm|selamlar|günaydın|gunaydin|iyi akşamlar|'
    r'iyi geceler|hoşçakal|görüşürüz|gorusuruz)\b',
    re.IGNORECASE,
)

CHAT_QUESTION = re.compile(
    r'\b(nasıl|nasil|neden|niçin|nicin|nerede|nerde|kim|ne zaman|'
    r'misin|mısın|musun|müsün|misin)\b',
    re.IGNORECASE,
)

_FINISH_RE = re.compile(
    r'\s*(?:FINISHED|\[END\]|<END>|DONE\b|\[DONE\]).*$',
    re.IGNORECASE | re.DOTALL,
)


def _clean(text: str) -> str:
    return _FINISH_RE.sub('', text.strip()).strip()


def is_chat_message(text: str) -> bool:
    t = text.strip()
    if not t:
        return True
    low = t.lower()

    # 1. ÖNCE KOMUT KELİMESİ (en yüksek öncelik)
    command_words = (
        "çalıştır", "calistir", "yap", "oluştur", "olustur",
        "sil", "kopyala", "taşı", "tasi", "indir", "kur",
        "aç", "ac", "kapat", "göster", "goster", "bul",
        "yükle", "yukle", "yaz", "düzenle", "duzenle",
        "ekle", "değiştir", "degistir", "güncelle", "guncelle",
        "temizle", "yeniden adlandır", "başlat", "baslat",
        "durdur", "izle", "kontrol et", "listele",
    )
    if any(w in low for w in command_words):
        return False

    # 2. Dosya uzantısı → GÖREV
    if any(c in t for c in (".apk", ".py", ".sh", ".txt", ".json", ".md", ".xml", ".zip")):
        return False

    # 3. Kod bloğu / run_command → GÖREV
    if "```" in text or "<run_command>" in text:
        return False

    # 4. Path → GÖREV
    if "/" in t:
        return False

    # 5. Kısa + sohbet kelimesi → SOHBET
    if len(t) < 60 and CHAT_KEYWORDS.search(low):
        return True

    # 6. Soru + sohbet sorusu → SOHBET
    if "?" in t and len(t) < 80 and CHAT_QUESTION.search(low):
        return True

    # 7. Kimlik sorusu → SOHBET
    if re.search(r'\b(sen|kendin|adın|adin)\b.*\b(kim|ne|nasıl|nasil)\b', low):
        return True

    # 8. Kısa + hiçbir şey yok → SOHBET
    if len(t) < 40:
        return True

    # 9. Aksi halde → GÖREV
    return False

def generate_plan(client: DeepSeekClient, request: str) -> List[str]:
    if is_chat_message(request):
        return []

    prompt = (
        "Görevi 2-4 ANA adıma böl. SADECE numaralı liste yaz:\n"
        "1. adım\n2. adım\n\n"
        "KURAL: Her adım tek bir eylem. Dosya yolu/komut yazma.\n"
        "KURAL: 'komut çalıştır', 'ortamı hazırla', 'kontrol et' gibi "
        "içi boş adımlar YASAK. Sadece somut, yapılabilir adımlar.\n\n"
        f"Görev: {request}"
    )

    try:
        chunks = []
        for chunk in client.complete(prompt):
            chunks.append(chunk)
        text = _clean("".join(chunks))

        steps = []
        for line in text.split("\n"):
            line = line.strip()
            m = re.match(r'^\d+[.)]\s*(.+)$', line)
            if m:
                step = m.group(1).strip()
                step = _clean(step)
                if step:
                    steps.append(step)
        return steps[:10]
    except Exception as e:
        log.warning(f"Plan üretilemedi: {e}")
        return []
