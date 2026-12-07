---
name: archify
description: Mimari/akış/sıra/veri-akışı/durum/ERD/sınıf/ağaç/zaman çizelgesi diyagramı veya tek sayfalık açıklayıcı üret; tek parça HTML+SVG, koyu/açık tema, stil önayarı — çizmeden önce oku
tags: diyagram, mimari, architecture, akis, workflow, sequence, dataflow, lifecycle, erd, svg, html, stil, blueprint, archify, sema, cizim
---

# Archify (uyarlama: tt-a1i/archify, MIT)

Fikir/sistem/kod tabanı → doğrulanmış, tek dosyalık, gezilebilir diyagram. Dashboard DEĞİL.

## 1. Tür seç
- architecture: bileşen, servis, sınır (bulut/güvenlik) · workflow: süreç, onay, CI/CD
- sequence: istek/yanıt zinciri, async iz · dataflow: boru hattı, ETL, kaynak→tüketici
- lifecycle: durum geçişleri, retry, terminal durum · erd: tablo, anahtar, kardinalite
- class: tür/arayüz/ilişki · tree: tek-ebeveynli ayrışma · timeline: ne zaman oldu · waterfall: zaman nereye gitti
- Kararsızsan: en çok "kim kime ne zaman" varsa sequence, "ne nelerden oluşur" ise architecture.

## 2. Önce kanıt, sonra çizim
- Gerçek kod tabanıysa: önce `python -m agent.codegraph find|show|impact` ile dosya/import kanıtını topla; olmayan bileşeni UYDURMA.
- Kullanıcı Mermaid verdiyse yalnız topoloji+anlamı oku, sıfırdan çiz (flowchart→workflow, sequenceDiagram→sequence, stateDiagram→lifecycle, erDiagram→erd, classDiagram→class).
- Kişisel olgu (tarih, tutar) eksikse sor; uydurma.

## 3. Stil önayarı (üçünden biri; yoksa Classic)
- Classic: nötr, açık zemin, ince çizgi — rapor/doküman.
- Blueprint: koyu mavi zemin, ızgara, teknik çizim hissi — mimari/altyapı.
- Signal Flow: akış vurgusu, yönlü hareket/ok animasyonu — pipeline/istek yolu.
- Renk CSS değişkeniyle (satıriçi renk yok); koyu/açık tema `prefers-color-scheme` + düğme; ok renkleri anlama göre (dış, ön yüz, mesaj kuyruğu, güvenlik, arka yüz, bulut).

## 4. Çizim kuralları
- Önce soyutlama düzeyi: ana kullanıcı yolu + gerekli dallar; her düğüm/ok sayısı hedef değil. Ok etiketi gerçek ilişkiyi söylesin.
- Otomatik yerleşim yok: ızgaraya oturt, çizgi düğüm üstünden geçmesin, çapraz kesişmeyi azalt, etiketlere yer bırak.
- ERD: her fiziksel kolon tabloda, anahtar rolü (pk/fk/unique) belirtilsin; fk → `references` yaz.
- Telefonda yatay kaymasın (viewBox + `max-width:100%`), metin okunur boyutta.

## 5. Teslim
- Çıktı: `reports/diyagram/<tur>-<slug>.html` (tek dosya, satıriçi SVG+CSS, dış bağımlılık yok). Linki ver, 1 satır özet.
- Doğrula: dosya açılıyor, boş/taşan düğüm yok, kenarlar gerçek düğümlere bağlı. Görsel inceleme YAPMADIYSAN "otomatik kontrol, görsel incelenmedi" de.
- Okunuşu değiştiren her şeyi söyle (atlanan kısım, örnek değerler, eksik kanıt).

## Losmanchos'ta
- Resmî araç (Node gerekir, opsiyonel): `npx skills add tt-a1i/archify -g`; Termux'ta `pkg install nodejs`. Yoksa yukarıdaki kuralla HTML+SVG'yi kendin yaz.
- Beyin/görev grafı için ayrı araç var: `tools/beyin_graph.py`, `tools/board_graph.py` — onları bununla değiştirme.
