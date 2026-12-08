---
name: test-yaz
description: İyi test yaz — davranış kilidi, kenar durum, hızlı+hedefli; her değişime test (evrim kapısı şart koşar)
tags: test, pytest, davranis, kenar durum, golden, karakterizasyon, kapsam
---

# Test Yaz

Her değişikliğe `tests/test_<modul>.py` — evrim kapısı bunu çalıştırır.

## İlke
- **Davranışı** test et, uygulamayı değil (iç detaya kilitleme).
- Kenar durum: boş/None, sınır, hata yolu, Türkçe/Unicode, büyük girdi.
- **Golden/karakterizasyon:** mevcut davranışı dondur; bilerek değiştirince testi güncelle, yoksa elleme.
- Hızlı + bağımsız: ağ yok (sahte client/page enjekte et), dosya için tmp_path.

## Biçim
- Ad: `test_<ne>_<beklenen>`; tek kavram/test. Açık assert mesajı.
- Hedefli koş: `python -m pytest -q tests/test_<modul>.py`; push öncesi bir kez tam suite.

## Tuzak
- Sahte başarı yok: testi zayıflatıp "geçti" deme. Sandbox'ta koşmayanı "denenmedi" yaz.
