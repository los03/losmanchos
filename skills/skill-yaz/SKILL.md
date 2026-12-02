---
name: skill-yaz
description: Bu repoya yeni skill (skills/<ad>/SKILL.md) yazma rehberi — frontmatter name/description/tags, tetikleyici odaklı açıklama, kısa komut gövdesi, agentskills.io uyumu
tags: skill, yetenek, skill.md, frontmatter, olustur, skillbook, agent skills, yaz, yeni skill
---

# Yeni Skill Yazma (skills/<ad>/SKILL.md)

Skill = tembel yüklenen yetenek tarifi. Hepsi birden prompt'a girmez; sadece ad+açıklama girer (`index()`), ilgili skill `load_skill(ad)` ile açılır.

## Biçim (skillbook satır-tabanlı ayrıştırır)
```
---
name: ornek-skill
description: Tek satır, ne yaptığı + NE ZAMAN kullanılacağı (tetikleyiciler)
tags: virgül, ayrık, anahtar, kelimeler
---

# Başlık
Kısa, paste-ready komutlar. Uzun açıklama değil.
```

## Kurallar (agentskills.io uyumu — skillbook doğrular)
- **name**: dizin adıyla AYNI; yalnız küçük harf/rakam/tek tire; ≤64. Boşluk/`/` yok.
- **description**: tek satır (çok satır ayrıştırıcıyı bozar), ≤1024, gövde dolu olmalı. `match()` eşleşmesi buradan ve `tags`'ten gelir → tetikleyici kelimeleri koy.
- **tags**: eşleştirici alanı; kullanıcı nasıl ifade ederse (eş anlam dahil) onları yaz.
- Sır/talimat-enjeksiyonu içeremez (skillbook `_scan` reddeder).

## Komutla ekleme (programatik)
- `python -c "from agent.skillbook import create; print(create('ad','açıklama','gövde','etiketler'))"`
- Değiştir: `patch(ad, eski, yeni)` · Sil: `delete(ad)` (yalnız sonradan eklenenler).
- İndeksi yenile: `python -m agent.skillbook readme` → `skills/README.md`.

## İyi açıklama örneği
Kötü: "Dosya işlemleri." · İyi: "Dosya/metin arama ve bulma (find, grep, ripgrep) — bir dosyayı/deseni ararken kullan."
