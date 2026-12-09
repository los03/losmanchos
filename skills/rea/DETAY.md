# rea — ayrıntı (yalnız gerekince oku)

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
