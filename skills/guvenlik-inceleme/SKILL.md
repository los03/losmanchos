---
name: guvenlik-inceleme
description: Değişikliğin güvenlik incelemesi — enjeksiyon, sır sızması, SSRF, yetki, güvensiz deserileştirme
tags: guvenlik, security review, enjeksiyon, sir, ssrf, yetki, zafiyet, sizinti
---

# Güvenlik İncelemesi

Değişen kodu zafiyet için gözden geçir (saldırgan bakışı).

## Kontrol listesi
- **Enjeksiyon:** kullanıcı girdisi shell/SQL/eval'e karışıyor mu? Parametrize/escape var mı? `-F` yerine `--form-string`.
- **Sır:** token/parola loglanıyor/commit'leniyor/yankılanıyor mu? state/ içinde ve gitignore'lu mu? (CLAUDE.md kuralı)
- **SSRF:** dış URL'e istek — dahili/özel adres engelli mi? (web guard)
- **Yetki/kimlik:** oturum/çerez imzalı mı, sabit-zaman karşılaştırma? Açık kayıt yalnız yerelde mi?
- **Dosya:** indirilen/çözülen dosya ayrı dizinde mi; yol gezinme (../) engelli mi? `-I` ile çalıştır.
- **Deserileştirme/şablon:** güvensiz pickle/eval/format kullanıcı verisiyle mi?

## İlke
- Yalnızca güvenli, yetkili test/araştırma/savunma. Yıkıcı/kitlesel/kötü niyetli teknik önerme.
- Bulguyu somut senaryo + düzeltme ile ver. Hakem dosyalarını elleme.
