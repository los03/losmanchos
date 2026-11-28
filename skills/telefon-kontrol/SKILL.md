---
name: telefon-kontrol
description: Termux'ta telefonu kontrol et — bildirim, pano, pil, titreşim, sesli bildirim, fener, konum; ortam.probe telefon yeteneği görünce kullan
tags: telefon, termux, termux-api, bildirim, notification, pano, clipboard, pil, battery, titresim, vibrate, tts, sesli, fener, torch, konum, location
---

# Telefon Kontrolü (Termux API)

`ortam.probe()` "telefon:..." yeteneği gösteriyorsa bu araçları kullan. Yoksa (Actions/sandbox)
araçlar nazikçe "yok" döner — zorlama, atla. Araçlar `tools/telefon.py`'de, otomatik kayıtlı.

## Araçlar
- `telefon_bildirim(baslik, metin)` — ekrana bildirim (ör. "recon bitti", "test kırmızı")
- `telefon_sesli_soyle(metin)` — sesli bildirim (TTS); kısa tut
- `telefon_pil()` — "pil %87 · CHARGING · 29C"
- `telefon_pano_oku()` / `telefon_pano_yaz(metin)` — kullanıcıyla hızlı veri alışverişi
- `telefon_titret(ms)` — dikkat çek
- `telefon_fener(ac)` — fener aç/kapa
- `telefon_konum()` — yaklaşık enlem/boylam (izin gerekebilir)
- `telefon_kameralar()` — hangi kameralar/özellikler (çekim öncesi bak)
- `telefon_kamera('0')` — arka(0)/ön(1) kameradan foto çek; GİZLİLİK: telefona yerel kaydeder, yolu döner, repoya/bus'a YÜKLEMEZ. "görme" yeteneği budur.

## Ne zaman
- Uzun bir iş (recon/analiz/evrim turu) bitince → `telefon_bildirim` ile haber ver.
- Kullanıcı "panodakini al / şunu panoya koy" derse → pano araçları.
- Önemli/acil durum (kırmızı test, hata) → bildirim + kısa `telefon_sesli_soyle`.

## Kural
- Gereksiz bildirim yağmuru yapma; yalnız kullanıcının isteyeceği olaylar.
- Sır/gizli veri gönderme. Kurulum: `pkg install termux-api` + Termux:API uygulaması.
