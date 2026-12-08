---
name: tablo-excel
description: Excel/CSV (.xlsx) oku/üret/düzenle — formül, biçim, grafik, temizlik; tablo veri çıktısı
tags: xlsx, excel, csv, tablo, formul, veri temizleme, pivot, rapor
---

# Tablo (Excel/.xlsx, CSV)

Tablo veri girdi/çıktı.

## Araç
- Oku/yaz/formül/biçim: `openpyxl`. Veri işleme: `pandas` (varsa). CSV: stdlib `csv`.
- Kurulum: `pip install openpyxl pandas`.

## İşler
- **Temizlik:** bozuk satır/başlık, boşluk, tür düzeltme; sonucu düzgün tabloya.
- **Hesap:** formül ya da pandas ile topl/ortalama/pivot.
- **Çıktı:** başlık satırı donuk, sayı biçimi, gerekirse grafik (veri-gorsel skill'i).

## Not
- Büyük dosyayı satır satır/parça işле; tümünü belleğe/LLM'e yükleme.
- İndirilen dosyayı ayrı dizinde, `-I` ile. Çıktı yolunu tam ver.
