---
name: veri-gorsel
description: Grafik/çizelge/pano üret; doğru grafik türü, erişilebilir renk, net eksen/etiket — çizmeden önce oku
tags: grafik, gorsellestirme, dataviz, chart, pano, renk, svg, rapor, veri
---

# Veri Görselleştirme

Herhangi bir grafik/çizelge çizmeden ÖNCE oku.

## Tür seç (veriye göre)
- Zaman serisi → çizgi. Kategori karşılaştırma → bar. Parça-bütün → yatay yığılı bar (pasta'dan iyi). Dağılım → scatter/histogram. İlişki → scatter.
- Az kategori (≤7) kuraldır; çoksa grupla/"diğer".

## Renk
- Kategorik: ayırt edilebilir, marka-nötr palet; sıralı veri için tek renk tonlaması, diverjan için iki uçlu.
- Renkle KODLADIĞINI metin/etiketle de ver (renk körü + siyah-beyaz baskı).
- Koyu/açık temada okunur olsun; arka planla kontrast yeterli.

## Düzen
- Eksen etiketi + birim şart; başlık bulguyu söylesin ("Satış arttı" > "Satış").
- Izgara ince, veri mürekkebi yüksek; süs yok. Telefonda yatay kaymasın.

## Losmanchos'ta
- Hızlı grafik: SVG üret (stdlib) ya da matplotlib varsa kullan; raporu `reports/` altına yaz.
- Beyin sayfası/HTML rapor isteniyorsa tek dosya, satıriçi stil.
