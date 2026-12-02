---
name: dosya-ara
description: Dosya/metin arama ve bulma (find, grep, ripgrep)
tags: dosya, ara, bul, find, grep, metin, içerik, search
---
# Dosya ve Metin Arama
- İsme göre: `find ~ -iname "*anahtar*" 2>/dev/null`
- İçeriğe göre (hızlı): `command -v rg && rg -n "desen" ~/klasor || grep -rn "desen" ~/klasor 2>/dev/null`
- Boyuta göre büyük dosyalar: `find ~ -type f -size +50M -exec ls -lh {} \; 2>/dev/null`
- Son değişenler: `find ~ -type f -mtime -1 2>/dev/null`
KURAL: `/` kökünde arama YAPMA (çok yavaş). ~ veya belirli klasörde ara. Çıktı uzunsa `| head`.
