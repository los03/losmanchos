---
name: apk-tersine
description: Android APK tersine mühendislik — apktool/jadx/androguard ile manifest, izinler, smali, string/endpoint çıkarımı (yalnızca yetkili/kendi APK'n)
tags: apk, android, tersine, reverse, apktool, jadx, androguard, smali, manifest, dex, decompile, string, endpoint, cert pinning, bug bounty
---

# Android APK Tersine Mühendislik (Termux)

Yalnızca **kendi uygulaman, yetkili test kapsamı ya da izinli araştırma** için. İzinsiz analiz/dağıtım yok.

## Kurulum (bir kez)
`pkg install -y jadx apktool aapt2 2>/dev/null; pip install androguard`

## Hızlı envanter (androguard — Termux dostu, GUI yok)
- Paket/izin/aktiviteler: `python -c "from androguard.core.apk import APK;a=APK('x.apk');print(a.get_package());print(a.get_permissions())"`
- Hedef SDK / min SDK: aynı APK nesnesinden `a.get_target_sdk_version()`, `a.get_min_sdk_version()`.

## Manifest + kaynaklar
- `apktool d -s -f x.apk -o out_apk` (`-s`: dex'i smali'ye açma, hızlı; manifest+res için yeter).
- Manifest: `cat out_apk/AndroidManifest.xml` — exported bileşen, intent-filter, `usesCleartextTraffic`, `networkSecurityConfig` ara.

## Kod + string/endpoint
- Java'ya çevir: `jadx -d out_jadx x.apk` (büyükse `--no-res -j 2`).
- Endpoint/sır avı: `grep -rniE "https?://|/api/|Bearer |api[_-]?key|secret|token" out_jadx/sources | sort -u | head -50`
- Smali (tek metot): `apktool d -f x.apk -o out_full` sonra `grep -rn "const-string" out_full/smali | grep -iE "http|key"`.

## Cert pinning / trafik (yetkili)
- Pinning sinyali: `grep -rniE "CertificatePinner|checkServerTrusted|network_security_config|sha256/" out_jadx out_apk`.
- Bypass için ayrı iş: APK'yi patch'leyip yeniden imzala (kendi test cihazında). Detay: ag-bypass / proxy akışı.

## Kural
- Büyük/ağır APK ya da GPU gerekiyorsa işi devret → `kaggle-is` skill'i.
- Çıktıyı `download/` altına yaz (git'e girmez). Bulguları kısa özetle; ham dump'ı prompt'a basma.
