---
name: gorev-plani
description: Çok adımlı görevi planla ve yürüt — metodoloji motoru, gözlemle doğrula, eksikse İHTİYAÇ bildir
tags: plan, gorev, metodoloji, method, dogrulama, ihtiyac, adim, otonom
---

# Görev Planı (çok adımlı yürütme)

Karmaşık görevi planla, yürüt, KANITLA.

## Akış
1. **Hedefi netleştir.** Başarı ölçütü ne (somut çıktı)? Bilinmeyeni başta sor/araştır.
2. **Böl.** Küçük adımlar; her adımın gözlemlenebilir bir çıktısı olsun.
3. **Yürüt + gözlemle.** Metodoloji motoru her adımı çalıştırır; `ls/pwd` gibi yönelim komutu KANIT değildir.
4. **Doğrula.** `_completion_verdict`: TAMAMLANDI/KISMEN/YAPILAMADI. Sonuç sıfır/bozuk/401 ise başarı sayma.
5. **Eksikse İHTİYAÇ bildir.** Tarayıcı/Actions, API anahtarı, site girişi, CAPTCHA — sessizce "yapılamadı" deme; NE gerektiğini söyle.

## İlke
- Uydurma "tamamlandı" yok; kanıt yoksa neden'i yaz.
- Token: dar okuma + graf; ağır iş Actions'ta. Her yeni davranışa test.
