---
name: belge-yaz
description: Word (.docx) ve genel belge üret/oku/düzenle — başlık/stil/tablo/görsel; paylaşılacak çıktı
tags: docx, word, belge, rapor, dokuman, tablo, sablon
---

# Belge (Word/.docx) Üret

İnsan okuyacak paylaşılabilir belge (rapor, teklif, özet).

## Araç
- `python-docx` (`pip install python-docx`). PDF çıktı istenirse önce .docx sonra dönüştür (libreoffice/pandoc varsa).

## İlke
- Başlık hiyerarşisi (H1/H2), kısa paragraf, maddeleme; stil tutarlı.
- Tablo gerçek tablo olsun (metin değil). Görsel eklerken alt metin.
- Sır/özel bilgi koyma; kullanıcı istemedikçe kişisel veri yazma.

## Losmanchos
- Çıktı `reports/` ya da çalışma dizinine; yolu kullanıcıya tam ver.
- Sandbox'ta kütüphane yoksa "denenmedi" + kurulum komutu.
- Basit rapor için Markdown/HTML de yeter; ağır .docx yalnız istenirse.
