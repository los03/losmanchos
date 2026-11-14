import re


TR_WORDS = re.compile(
    r'\b(ve|bir|bu|şu|o|için|ile|de|da|mi|mı|ne|nasıl|neden|'
    r'merhaba|selam|teşekkür|tamam|evet|hayır|çalıştır|yap|'
    r'oluştur|sil|göster|bul)\b',
    re.IGNORECASE,
)

EN_WORDS = re.compile(
    r'\b(the|a|an|and|or|but|is|are|was|were|be|have|has|'
    r'hello|hi|thanks|please|yes|no|run|make|create|delete|'
    r'show|find|what|how|why)\b',
    re.IGNORECASE,
)


def detect_lang(text: str) -> str:
    if not text:
        return "tr"
    tr = len(TR_WORDS.findall(text))
    en = len(EN_WORDS.findall(text))
    if tr >= en:
        return "tr"
    return "en"


def lang_instruction(lang: str) -> str:
    names = {"tr": "Türkçe", "en": "English"}
    return f"Kullanıcının dili: {names.get(lang, 'Türkçe')}. Bu dilde cevap ver."
