# -*- coding: utf-8 -*-
"""Projeyi sade dille anlatan /hakkinda metni (kullanıcı kafası karışınca)."""


def about_text() -> str:
    return (
        "## LOSMANCHOS NEDİR?\n"
        "Telefonunda (Termux) çalışan OTONOM bir ajan. Sen doğal dilde söylersin,\n"
        "o yapar. Düşünen kısım bir LLM (DeepSeek), eli-ayağı Termux.\n\n"
        "## BİR İSTEK GELİNCE SIRAYLA NE OLUR?\n"
        "1) Düz komutsa (ls, pip install...) → LLM'e sormadan DOĞRUDAN çalıştırır.\n"
        "2) Daha önce çözülmüşe benziyorsa → öğrendiğini LLM'siz tekrar uygular.\n"
        "3) Bilinen bir hata çıkarsa → kayıtlı çözümü hatırlar.\n"
        "4) Hiçbiri değilse → LLM düşünür, yapar; BAŞARIRSA ÖĞRENİR (bir dahakine sormaz).\n"
        "Amaç: zamanla LLM'i AZ kullanmak; kendi öğrenme katmanı büyüsün.\n\n"
        "## KENDİNİ GELİŞTİRME (EVRİM)\n"
        "/evrimles N: organizma gibi, N nesil boyunca kendi kodunu küçük küçük değiştirir,\n"
        "her değişikliği TEST eder; işe yararsa tutar (versiyon↑), bozarsa geri alır.\n"
        "Başka projelerden güvenli özellik de edinebilir (lisans+tarama+karantina).\n\n"
        "## GÜVENLİK\n"
        "Sadece geri dönüşü olmayan komutlar (rm -rf /sdcard gibi) engelli. Çöker/takılırsa\n"
        "bekçi toparlar, bilinen-iyi sürüme döner. Kendini bozacak değişikliği testler durdurur.\n\n"
        "## DURUMU GÖR\n"
        "/durum: versiyon, nesil, fitness, kaç görevi LLM'siz çözdüğü, öğrendikleri.\n"
        "/help: komutlar. Doğal dilde yaz; '!' ile ham geç."
    )
