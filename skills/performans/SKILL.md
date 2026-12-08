---
name: performans
description: Performans iyileştir — önce ölç, darboğazı bul, algoritma/IO düzelt, token/bellek tutumlu
tags: performans, hiz, profil, darbogaz, algoritma, io, bellek, token
---

# Performans

Tahminle değil ÖLÇEREK hızlandır.

## Akış
1. **Ölç:** nerede yavaş? `time`, basit sayaç, gerekirse `cProfile`. Darboğazı bul (çoğu zaman beklenmedik yerde).
2. **En büyük kazanç:** algoritma (O(n²)→O(n), küme/sözlük), tekrar eden IO/ağı önbellekle/toplu yap.
3. **Doğrula:** değişiklik sonrası yine ölç; hızlandı mı? Davranış testi yeşil mi?

## Losmanchos'a özel
- **Token = maliyet:** ham çıktı/dosya LLM'e basma; graf sorgusu + dar okuma. Gereksiz tur yok.
- Tam test/ağır iş Actions'ta; yerelde hedefli. Önbellek imzası (mtime) ile tekrar iş yapma.
- Mikro-optimizasyonla okunabilirliği bozma; önce ölçülen darboğaz.
