---
name: derin-arastirma
description: Bir konuyu çok kaynaktan araştır, karşılaştır, sentezle; tek sayfa yüzeysel özet değil, kaynaklı derli toplu rapor
tags: arastirma, web, search, web_getir, sentez, kaynak, karsilastirma, rapor, deep research
---

# Derin Araştırma

Çok kaynaktan araştırıp SENTEZLE — tek linke bakıp geçme.

## Akış
1. **Soruyu böl.** Ana soruyu 3-6 alt soruya ayır (ör. "X nedir / fiyat / alternatif / risk").
2. **Paralel ara.** `search`/web_ara ile her alt soru için 1-2 sorgu; aynı turda yolla.
3. **Oku, dökme.** Umut veren 2-3 sayfayı `web_getir` ile oku; uzun sayfayı DUMP etme, ilgili kısmı al.
4. **Çapraz doğrula.** Bir iddiayı tek kaynağa dayandırma; en az iki bağımsız kaynak ara. Çelişki varsa belirt.
5. **Sentez.** Bulguları alt-soru başlıklarıyla topla; her iddiaya kaynak (alan adı) iliştir.

## Kurallar
- Fiyat/stok/güncel olay gibi CANLI veri statik çekimle gelmezse: resmi API ya da Actions'ta tarayıcı gerekir (bunu söyle).
- Site giriş istiyorsa `tarayici_giris` / `sitelogin ekle`; CAPTCHA'yı kullanıcıya devret.
- Token tutumlu: özet yeterliyse tam metin çekme.
- Emin olmadığını "emin değilim" diye yaz; uydurma kaynak/sayı verme.

## Çıktı
Kısa yönetici özeti + maddeli bulgular (kaynaklı) + varsa açık sorular/riskler.
