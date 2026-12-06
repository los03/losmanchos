---
name: dokuman-yaz
description: Kod/özellik dokümante et — CODEMAP/docs güncel, kısa docstring, nasıl-çalışır; token-dostu
tags: dokuman, docstring, codemap, docs, aciklama, nasil calisir
---

# Dokümantasyon

Kod/özelliği gelecekteki ajan/kullanıcı anlayacak şekilde yaz.

## Nerede
- **Docstring:** her genel fonksiyon/modül — ne yapar, girdi/çıktı, örnek. Self-knowledge + graf bunu okur.
- **CODEMAP.md / docs/:** yeni modül/özellik eklenince kısa satır; büyük anlatım docs/ altına.
- **CLAUDE.md:** kalıcı kural/akış değişince (dikkatli, kısa).

## İlke
- Kısa ve doğru > uzun ve bayat. Kodla tutarlı tut (değişince güncelle).
- Token: CODEMAP/HANDOFF_ARSIV OKUMA, `grep`. Dev dosyayı dump etme.
- HANDOFF: her oturum 3-8 satır; roman yazma.
