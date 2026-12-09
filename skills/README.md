# Skills

Tembel yüklenen yetenekler. Her biri `skills/<ad>/SKILL.md`: YAML frontmatter
(`name`, `description`, `tags`) + talimat gövdesi. [Agent Skills] biçimiyle uyumlu
(ad: küçük harf/tire, ≤64; description ≤1024). Ajan ilgili skill'i `load_skill(ad)`
ile talep üzerine yükler — hepsi aynı anda prompt'a girmez.

Toplam: **37** skill. Bu dosya üretilir: `python -m agent.skillbook readme`.

| Skill | Ne işe yarar |
|---|---|
| [`ag-bypass`](./ag-bypass/SKILL.md) | Ağ/host engelini aşma (Termux) — Tor, proxy, alternatif kaynak |
| [`api-tasarim`](./api-tasarim/SKILL.md) | Temiz API/arayüz tasarımı — küçük yüzey, net isim, tutarlı dönüş, hata yolu, geri uyum |
| [`apk-tersine`](./apk-tersine/SKILL.md) | Android APK tersine mühendislik — apktool/jadx/androguard ile manifest, izinler, smali, s… |
| [`archify`](./archify/SKILL.md) | Mimari/akış/sıra/veri-akışı/durum/ERD/sınıf/ağaç/zaman çizelgesi diyagramı veya tek sayfa… |
| [`belge-yaz`](./belge-yaz/SKILL.md) | Word (.docx) ve genel belge üret/oku/düzenle — başlık/stil/tablo/görsel; paylaşılacak çık… |
| [`beyin-graf`](./beyin-graf/SKILL.md) | Beyin grafı canlı sayfa (tools/beyin_graph) — sunma, sohbetle düzenleme (@@BEYIN/@@GOREV)… |
| [`derin-arastirma`](./derin-arastirma/SKILL.md) | Bir konuyu çok kaynaktan araştır, karşılaştır, sentezle; tek sayfa yüzeysel özet değil, k… |
| [`dokuman-yaz`](./dokuman-yaz/SKILL.md) | Kod/özellik dokümante et — CODEMAP/docs güncel, kısa docstring, nasıl-çalışır; token-dostu |
| [`dosya-ara`](./dosya-ara/SKILL.md) | Dosya/metin arama ve bulma (find, grep, ripgrep) |
| [`git-akis`](./git-akis/SKILL.md) | Git/PR disiplini — tek çalışma dalı claude/continue, küçük commit, fetch+merge sonra push… |
| [`gorev-plani`](./gorev-plani/SKILL.md) | Çok adımlı görevi planla ve yürüt — metodoloji motoru, gözlemle doğrula, eksikse İHTİYAÇ… |
| [`guvenlik-inceleme`](./guvenlik-inceleme/SKILL.md) | Değişikliğin güvenlik incelemesi — enjeksiyon, sır sızması, SSRF, yetki, güvensiz deseril… |
| [`hata-ayikla`](./hata-ayikla/SKILL.md) | Sistematik hata ayıklama — yeniden üret, daralt, kök neden, en küçük düzeltme, regresyon… |
| [`kaggle-is`](./kaggle-is/SKILL.md) | Ağır/uzun işleri Kaggle'a devret — GPU, büyük APK analizi, toplu tarama, model eğitimi |
| [`kod-inceleme`](./kod-inceleme/SKILL.md) | Değişen diff'i HATA için incele (kod-kalite yazarken; bu gözden geçirirken) — correctness… |
| [`kod-kalite`](./kod-kalite/SKILL.md) | Kod yazarken/düzeltirken LLM tuzaklarından kaçınma kuralları — varsayımı doğrula, küçük o… |
| [`mcp-kur`](./mcp-kur/SKILL.md) | MCP sunucusu/istemcisi kur ve kullan — mcp_hub ile katalog/öner/oluştur; allow listeli, g… |
| [`paket-yonet`](./paket-yonet/SKILL.md) | Termux paket kurulumu/güncelleme (pkg, pip) |
| [`pdf-isle`](./pdf-isle/SKILL.md) | PDF oku/çıkar/birleştir/böl/doldur — metin+tablo çıkarımı, OCR (taranmış), sayfa işlemleri |
| [`performans`](./performans/SKILL.md) | Performans iyileştir — önce ölç, darboğazı bul, algoritma/IO düzelt, token/bellek tutumlu |
| [`prompt-iyilestir`](./prompt-iyilestir/SKILL.md) | LLM istemini iyileştir — net görev, bağlam, kısıt, çıktı biçimi; ezber değil prensiple dü… |
| [`rea`](./rea/SKILL.md) | Kaynağı olmayan derlenmiş yazılımı (ikili, paket, Electron/asar, firmware, jar) decompile… |
| [`recon-pasif`](./recon-pasif/SKILL.md) | Pasif keşif — subdomain, arşiv URL, sertifika (hedefe dokunmadan) |
| [`sadelestir`](./sadelestir/SKILL.md) | Kodu yeniden-kullanım/sadelik/verim için temizle (hata avı DEĞİL) — tekrarı tek yere al,… |
| [`sistem-bilgi`](./sistem-bilgi/SKILL.md) | Cihaz/sistem bilgisi — disk, bellek, CPU, paketler |
| [`skill-yaz`](./skill-yaz/SKILL.md) | Bu repoya yeni skill (skills/<ad>/SKILL.md) yazma rehberi — frontmatter name/description/… |
| [`sunum-yap`](./sunum-yap/SKILL.md) | Slayt/sunum (.pptx) üret — tek fikir/slayt, az metin, güçlü başlık, tutarlı tema |
| [`tablo-excel`](./tablo-excel/SKILL.md) | Excel/CSV (.xlsx) oku/üret/düzenle — formül, biçim, grafik, temizlik; tablo veri çıktısı |
| [`tarayici-oto`](./tarayici-oto/SKILL.md) | Tarayıcı otomasyonu — git/oku/tıkla/yaz, giriş-arkası bilgi (sitelogin), CAPTCHA'yı kulla… |
| [`telefon-kontrol`](./telefon-kontrol/SKILL.md) | Termux'ta telefonu kontrol et — bildirim, pano, pil, titreşim, sesli bildirim, fener, kon… |
| [`termux-api`](./termux-api/SKILL.md) | Termux:API araçları — bildirim, pil, konum, SMS, pano, titreşim |
| [`termux-tema`](./termux-tema/SKILL.md) | Termux arka plan/yazı rengini kalıcı değiştir (tema) |
| [`test-yaz`](./test-yaz/SKILL.md) | İyi test yaz — davranış kilidi, kenar durum, hızlı+hedefli; her değişime test (evrim kapı… |
| [`veri-gorsel`](./veri-gorsel/SKILL.md) | Grafik/çizelge/pano üret; doğru grafik türü, erişilebilir renk, net eksen/etiket — çizmed… |
| [`web-sayfa`](./web-sayfa/SKILL.md) | Tek dosya HTML sayfa/rapor/pano üret — satıriçi stil, koyu/açık tema, telefonda düzgün |
| [`web-vuln`](./web-vuln/SKILL.md) | Web zafiyet testi ipuçları — SQLi, XSS, header, dizin |
| [`webterm`](./webterm/SKILL.md) | Termux tek arayüz (agent.webterm), canlı git (livesync), oto-çekme (autopull), boşta oto-… |

[Agent Skills]: https://docs.claude.com/en/docs/agents-and-tools/agent-skills
