# -*- coding: utf-8 -*-
"""Prompt mühendisi katmanı: kullanıcının HAM isteğini LLM'e uygun forma sokar.

Amaç: kullanıcı "kolay" yazar, ajan bunu düzgün, net, yapılandırılmış bir isteğe
çevirir (kod istiyorsa dil/girdi/çıktı belirtir, arama ise net sorgu kurar...),
KULLANICIYA gösterir ("📝 İsteğini şöyle işledim: ...") ve düzeltilmiş hali işler.

Token dostu: çok kısa/net istekler ve `!` ile başlayanlar DOKUNULMADAN geçer.
Niyeti DEĞİŞTİRMEZ (selam selam kalır); sadece netleştirir ve biçimlendirir.
"""
import logging

log = logging.getLogger("los.prompt_engineer")

_SYS = (
    "Sen bir PROMPT MÜHENDİSİSİN. Kullanıcının ham isteğini, bir yapay zeka ajanının "
    "daha iyi yerine getirebileceği NET ve YAPILANDIRILMIŞ bir isteğe çevir.\n"
    "KURALLAR:\n"
    "- Kullanıcının NİYETİNİ DEĞİŞTİRME, yeni görev ekleme, kapsamı büyütme.\n"
    "- Kod isteniyorsa: dil, girdi/çıktı, davranış ve kısıtları netleştir.\n"
    "- Arama/araştırma ise: neyin aranacağını ve istenen çıktı biçimini netleştir.\n"
    "- Güvenlik/bug bounty ise: hedefi ve istenen testleri (aktif/pasif) koru.\n"
    "- Türkçe yaz, KISA tut, gereksiz süsleme yapma.\n"
    "- Zaten net ve kısa bir istekse AYNEN geri ver.\n"
    "- CEVABIN SADECE düzeltilmiş istek olsun. Açıklama, başlık, tırnak, 'İşte:' YAZMA."
)

# Bu uzunluğun altındaki istekler zaten yeterince basit kabul edilir (token tasarrufu)
_MIN_LEN = 12
_MAX_RAW = 2000      # çok uzun metni (yapıştırma) prompt mühendisine sokma


def should_refine(raw: str) -> bool:
    raw = (raw or "").strip()
    if not raw or raw.startswith("!") or raw.startswith("/"):
        return False
    if len(raw) < _MIN_LEN:
        return False
    if len(raw) > _MAX_RAW:
        return False
    return True


def _ask(client, raw: str) -> str:
    chunks = []
    for c in client.complete(raw, system_prompt=_SYS, task_type="chat"):
        chunks.append(c)
    return "".join(chunks).strip()


def refine(raw: str, client, on_info=None, enabled: bool = True):
    """(islenmis_istek, degisti_mi) döndürür. Hata/kapalı/gereksizse ham geri döner.

    `!` ön eki ham moddur: temizlenip olduğu gibi döner (mühendis atlanır).
    """
    raw = (raw or "").strip()
    if raw.startswith("!"):
        return raw[1:].strip(), False
    if not enabled or not should_refine(raw):
        return raw, False
    try:
        refined = _ask(client, raw)
    except Exception as e:
        log.warning("prompt refine atlandi: %s", e)
        return raw, False
    # Güvenlik: boş, çok kısaldı ya da çok şişti -> güvenme, ham kullan
    if not refined or len(refined) < 4:
        return raw, False
    if len(refined) > len(raw) * 4 + 200:
        return raw, False
    # Anlamlı fark yoksa bildirme (gürültü olmasın)
    if refined.strip().lower() == raw.strip().lower():
        return raw, False
    if on_info:
        on_info("📝 İsteğini şöyle işledim:\n   " + refined.replace("\n", "\n   "))
    return refined, True
