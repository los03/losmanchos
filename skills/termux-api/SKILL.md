---
name: termux-api
description: Termux:API araçları — bildirim, pil, konum, SMS, pano, titreşim
tags: termux, bildirim, notification, pil, batarya, konum, sms, pano, clipboard, kamera, titreşim, api
---
# Termux:API Kullanımı
Önce kurulu mu: `command -v termux-battery-status || pkg install -y termux-api`
(Ayrıca telefonda Termux:API UYGULAMASI da kurulu olmalı — yoksa kullanıcıya söyle.)

- Bildirim: `termux-notification -t "Başlık" -c "İçerik"`
- Pil: `termux-battery-status` (JSON: yüzde, sıcaklık, şarj)
- Konum: `termux-location` (GPS; izin ister)
- Pano oku/yaz: `termux-clipboard-get` / `echo metin | termux-clipboard-set`
- Titreşim: `termux-vibrate -d 500`
- SMS gönder: `termux-sms-send -n NUMARA "metin"` (izin ister)
- Kamera foto: `termux-camera-photo -c 0 foto.jpg`
- WiFi bilgi: `termux-wifi-connectioninfo`
KURAL: izin gereken (konum/sms/kamera) işlerde kullanıcıya ne yapacağını önce söyle.
