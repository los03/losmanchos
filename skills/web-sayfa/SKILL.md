---
name: web-sayfa
description: Tek dosya HTML sayfa/rapor/pano üret — satıriçi stil, koyu/açık tema, telefonda düzgün
tags: html, web sayfa, rapor, pano, artifact, css, tek dosya, responsive
---

# Web Sayfa / HTML Rapor

Tek dosya, bağımsız HTML (rapor, pano, mini araç).

## Kural
- Tek .html; stil satıriçi/`<style>`, JS satıriçi. Dış kaynak gerekirse sabit sürümlü CDN.
- Renkleri `:root` değişkeninde tanımla; koyu/açık tema (`prefers-color-scheme`) destekle; `body`'ye arka plan ver.
- Telefon genişliğinde yan kaydırma YOK; 16px kenar boşluğu.
- `<title>` 2-4 kelime ad; açıklama ayrı.

## Losmanchos
- Beyin sayfası şablonu değişince: `node --check` + `tests/test_beyin_graph.py`.
- Çıktı `reports/`; yolu kullanıcıya ver. Veri grafiği için veri-gorsel skill'i.
