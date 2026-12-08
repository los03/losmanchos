---
name: pdf-isle
description: PDF oku/çıkar/birleştir/böl/doldur — metin+tablo çıkarımı, OCR (taranmış), sayfa işlemleri
tags: pdf, metin cikar, tablo, ocr, birlestir, bol, form, belge
---

# PDF İşleme

PDF okuma/çıkarma/birleştirme/bölme.

## Araç (stdlib dışı; varsa kullan, yoksa kur/öner)
- Metin/tablo: `pdfplumber` ya da `pypdf`. Birleştir/böl/döndür: `pypdf`. Taranmışsa OCR: `pytesseract`+`pdf2image` (tesseract gerek).
- Termux'ta kurulum: `pip install pypdf pdfplumber`; OCR için `pkg install tesseract poppler`.

## Akış
1. Metin katmanı var mı bak (seçilebilir metin). Yoksa taranmıştır → OCR.
2. Metin: sayfa sayfa çıkar; tablo için pdfplumber `extract_tables`.
3. Çıktıyı `download/`/çalışma dizinine yaz; indirilen PDF'i AYRI dizinde, `-I` ile işle (güvenlik).

## Not
- Büyük PDF'i tümden LLM'e basma; ilgili sayfaları al.
- Sandbox'ta araç yoksa "denenmedi" yaz, Termux komutunu ver.
