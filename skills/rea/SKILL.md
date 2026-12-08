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

## 3. Karşılaştırma
- İki sürüm: dosya listesi + hash farkı → değişen fonksiyon/string farkı → "ne değişti, neden önemli".

## 4. Rapor (kısa)
Hedef/hash · yöntem · bulgular (kanıtlı) · belirsizler · sınırlar (ne YAPILMADI). Sandbox'ta denenemeyeni "denenmedi" yaz.

## Losmanchos'ta
- Termux araçları (varsa): `file`, `strings`, `readelf`, `objdump`, `unzip`, `jadx`, `apktool`, `node` (asar için `npx asar extract`). Yoksa İHTİYAÇ bildir (kurulum), olmayan aracı "kullandım" deme.
- Android paketleri için ayrıca `apk-tersine` skili var; bu skill genel çerçeve ve kanıt disiplini.
- Resmî REA MCP sunucusu (npm `rea-agents`, MIT; yalnız github.com/morluto/rea / npm paketi resmîdir, benzer adlı repo/kopya indirme): `python -m agent.mcp_hub ensure rea --kur` (sürüm sabit 6.10.1; Node>=22 gerekir; ~220 MB). Önce `rea doctor` (salt-okunur) ne eksik gösterir. Statik JS/Electron analizi motor istemez; native decompile Ghidra+JDK ister (Termux'ta çoğunlukla YOK → İHTİYAÇ bildir). Kurulu değilse yukarıdaki elle yol geçerli.
- Ağır/native iş Termux'ta değil Actions'ta: `.github/workflows/rea.yml` (workflow_dispatch: hedef + komut + yetki='evet'; rapor artifact 'rea-rapor'). main'e birleşmeden tetiklenmez.
- `rea setup` agent yapılandırma dosyalarını yeniden yazar: otomatik çalıştırma, kullanıcıya sor.
