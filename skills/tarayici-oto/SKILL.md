---
name: tarayici-oto
description: Tarayıcı otomasyonu — git/oku/tıkla/yaz, giriş-arkası bilgi (sitelogin), CAPTCHA'yı kullanıcıya devret
tags: tarayici, playwright, otomasyon, giris, login, sitelogin, captcha, scraping, gezinti
---

# Tarayıcı Otomasyonu

JS/dinamik/giriş-arkası sayfalar için gerçek tarayıcı.

## Araçlar
- `tarayici_git(url)` render içerik (oturum kalıcı), `tarayici_bak`, `tarayici_tikla(metin)`, `tarayici_yaz(alan, metin)`, `tarayici_kapat`.
- **Giriş-arkası:** `tarayici_giris(site)` kayıtlı kimlikle girer. Kimlik ekleme (parola SOHBETE yazılmaz): `python -m agent.sitelogin ekle <site> <kullanıcı> <parola>`.

## Akış
1. `tarayici_git(hedef)`. İçerik giriş istiyorsa (method motoru otomatik sezer): kimlik varsa oto-giriş + yeniden çek; yoksa kullanıcıya "sitelogin ekle ..." de.
2. **CAPTCHA/2FA:** otomatik ÇÖZME (bot korumasını aşmak olur) — kullanıcıya devret, o çözsün, sonra devam.
3. Fiyat/stok gibi canlı veri: domcontentloaded sonrası networkidle bekle; yine gelmezse API öner.

## Ortam
- Termux'ta Playwright çalışmaz (Android) → gerçek tarayıcı işi Actions/masaüstü. Termux'ta okuma için web_getir, açma için web_ac.
- Yalnız http/https; dahili adres SSRF korumasıyla red.
