---
name: hata-ayikla
description: Sistematik hata ayıklama — yeniden üret, daralt, kök neden, en küçük düzeltme, regresyon testi
tags: debug, hata, ayikla, kok neden, yeniden uret, bisect, log, regresyon
---

# Hata Ayıklama

Tahminle kod değiştirme; önce ANLA.

## Adımlar
1. **Yeniden üret.** En küçük, kesin tetikleyen girdi/komut. Üretemiyorsan önce onu kur.
2. **Daralt.** Hatanın nerede olmadığını ele; `codegraph impact` ile şüpheli yolu çıkar; ikili arama (bisect) / log ekle.
3. **Kök neden.** Belirti değil, NEDEN. "Niye bu değer?" diye geriye yürü.
4. **En küçük düzeltme.** Kök nedeni gider, yan etkiyi minimumda tut.
5. **Kilitle.** Hatayı yakalayan kırmızı test yaz → düzelt → yeşil. Regresyon korunur.

## Araç
- `agent.hizli kos -- <komut>` (son satırlar), hedefli pytest, `codegraph`.
- Log/çıktıyı ham ham LLM'e basma; ilgili satırı al.
