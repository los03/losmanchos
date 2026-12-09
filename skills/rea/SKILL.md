---
name: rea
description: Kaynağı olmayan derlenmiş yazılımı (ikili, paket, Electron/asar, firmware, jar) decompile edip İSPATLI analiz et; REA (Reverse Engineer Anything) yaklaşımı — yetki kapısı, kanıt-önce, sürüm karşılaştırma
tags: rea, tersine, mühendislik, reverse, decompile, decompiler, ikili, binary, asar, electron, firmware, paket, jar, kaynak, çöz, deobfuscate, disassemble, kanıt
---

# REA — Reverse Engineer Anything (uyarlama: morluto/rea, MIT)

Dayanak kaynak koda değil, ARTEFAKTIN KENDİSİNE olsun. Tam kaynak deposu varsa REA kullanma: normal grep/codegraph yeter.

## 0. Yetki kapısı (önce, atlanmaz)
- Hedef kullanıcının KENDİ yazılımı mı, yazılı izinli bir program/lab mı, yoksa kamuya açık lisansı analize izin veriyor mu? Belirsizse DUR ve sor.
- Yalnız analiz/belgeleme: davranışı anlat, uyumluluk/güvenlik bulgusu çıkar. Lisans/koruma kırma, kayıt-anahtarı üretme, izinsiz yeniden dağıtım YOK.

## 1. Artefakt türünü belirle (`file`, uzantı, ilk baytlar)
- Native (ELF/PE/Mach-O) · Yönetilen (.NET, Java jar/class) · Android paketi · Electron (`app.asar`) · JS/minify + source map · Firmware/imaj · Kurulum paketi (deb/msi/zip).
- Her tür için araç ailesi farklı: native→disassembler, jar/APK→jadx/Fernflower, asar→aç+JS, firmware→binwalk benzeri.

## 2. Kanıt-önce çalışma
1. Sakin başla: hash (sha256), boyut, meta, string'ler, import/export, bağımlılıklar.
2. Sonra decompile/aç; çıktıyı DİSKE yaz (`reports/rea/<ad>/`), ham dökümü sohbete basma.
3. Her iddia için kanıt göster: dosya yolu + satır/fonksiyon + alıntı (kısa). Kanıtsız "büyük olasılıkla" → "doğrulanmadı" diye işaretle.
4. Obfuscation varsa (R8/minify): ad değil davranışa bak (çağrılan API, URL, sabitler); yeniden adlandırmayı ayrı not et.
5. Çalıştırma gerekiyorsa yalnız izole ortamda ve istenmişse; gizli/anahtar bulursan RAPORA yazma, "var" de ve konumunu maskele.

## Ayrıntı
Sürüm karşılaştırma, rapor biçimi, araçlar, REA MCP kurulumu (Node≥22, ~220 MB), Actions `rea.yml`: `skills/rea/DETAY.md` (gerekince oku).
