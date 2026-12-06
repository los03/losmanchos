---
name: api-tasarim
description: Temiz API/arayüz tasarımı — küçük yüzey, net isim, tutarlı dönüş, hata yolu, geri uyum
tags: api, arayuz, tasarim, isimlendirme, hata, geri uyum, sozlesme
---

# API / Arayüz Tasarımı

Modül/fonksiyon/uç tasarlarken.

## İlke
- **Küçük yüzey:** en az genel fonksiyon; gerisi `_` özel. Tek sorumluluk.
- **Net isim:** ne yaptığını söylesin (Türkçe tutarlı: `ekle/sil/al/listele`).
- **Tutarlı dönüş:** başarı/hata aynı şekil ({"ok": bool, ...}); istisna mı dönüş mü — bir seç, tut.
- **Hata yolu:** beklenen hatayı yut ve anlamlı dön; beklenmeyeni yükselt. Sessiz yutma yok.
- **Geri uyum:** imza değişince çağıranları (`codegraph impact`) güncelle; mümkünse varsayılanla koru.

## Losmanchos
- Araç fonksiyonları registry'ce otomatik taranır — genel ad = araç; yardımcıya `_` öneki.
- Her yeni genel fonksiyona test + docstring (self-knowledge/graf okuyor).
