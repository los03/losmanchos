---
name: sadelestir
description: Kodu yeniden-kullanım/sadelik/verim için temizle (hata avı DEĞİL) — tekrarı tek yere al, ölü kodu sil
tags: sadelestir, simplify, refactor, tekrar, dry, olu kod, verim, temizlik
---

# Sadeleştir (kalite temizliği)

Yalnız kalite — hata için kod-inceleme. Davranışı DEĞİŞTİRMEDEN sadeleştir.

## Ara
- **Tekrar:** aynı mantık ≥2 yerde → tek yardımcıya al (registry'ye sızmasın: `_` öneki).
- **Ölü kod:** `codegraph orphans` → kullanılmayanı sil (git geri alır).
- **Uzun metot:** 150+ satır → küçük `_yardımcı`lara böl.
- **Verim:** gereksiz döngü/kopya, O(n²) yerine küme/sözlük, tekrar tekrar dosya okuma → bir kez.
- **Karmaşık koşul:** erken `return` ile iç içe if'leri düzleştir.

## Kural
- Her sadeleştirmeden sonra `agent.hizli test` yeşil kalmalı (davranış değişmedi kanıtı).
- Küçük adım, ayrı commit. Aynı turda devasa refactor + özellik yok.
- Okunabilirlik > zekâ gösterisi.
