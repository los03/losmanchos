# Skills

Tembel yüklenen yetenekler. Her biri `skills/<ad>/SKILL.md`: YAML frontmatter
(`name`, `description`, `tags`) + talimat gövdesi. [Agent Skills] biçimiyle uyumlu
(ad: küçük harf/tire, ≤64; description ≤1024). Ajan ilgili skill'i `load_skill(ad)`
ile talep üzerine yükler — hepsi aynı anda prompt'a girmez.

Toplam: **37** skill. Bu dosya üretilir: `python -m agent.skillbook readme`.

| Skill | Ne işe yarar | Etiketler |
|---|---|---|
| [`ag-bypass`](./ag-bypass/SKILL.md) | Ağ/host engelini aşma (Termux) — Tor, proxy, alternatif kaynak | ağ, engel, bloklu, connection reset, tor, proxy, vpn, erişilemiyor, overpass, bypass |
| [`api-tasarim`](./api-tasarim/SKILL.md) | Temiz API/arayüz tasarımı — küçük yüzey, net isim, tutarlı dönüş, hata yolu, geri uyum | api, arayuz, tasarim, isimlendirme, hata, geri uyum, sozlesme |
| [`apk-tersine`](./apk-tersine/SKILL.md) | Android APK tersine mühendislik — apktool/jadx/androguard ile manifest, izinler, smali, string/endpoint çıkarımı (yalnızca yetkili/kendi APK'n) | apk, android, tersine, reverse, apktool, jadx, androguard, smali, manifest, dex, decompile, string, endpoint, cert pinning, bug bounty |
| [`archify`](./archify/SKILL.md) | Mimari/akış/sıra/veri-akışı/durum/ERD/sınıf/ağaç/zaman çizelgesi diyagramı veya tek sayfalık açıklayıcı üret; tek parça HTML+SVG, koyu/açık tema, stil önayarı — çizmeden önce oku | diyagram, mimari, architecture, akis, workflow, sequence, dataflow, lifecycle, erd, svg, html, stil, blueprint, archify, sema, cizim |
| [`belge-yaz`](./belge-yaz/SKILL.md) | Word (.docx) ve genel belge üret/oku/düzenle — başlık/stil/tablo/görsel; paylaşılacak çıktı | docx, word, belge, rapor, dokuman, tablo, sablon |
| [`beyin-graf`](./beyin-graf/SKILL.md) | Beyin grafı canlı sayfa (tools/beyin_graph) — sunma, sohbetle düzenleme (@@BEYIN/@@GOREV), şablon değişince test | beyin, graf, beyin_graph, nöron, sinaps, düğüm, @@BEYIN, @@GOREV, canlı sayfa, serve, 8099 |
| [`derin-arastirma`](./derin-arastirma/SKILL.md) | Bir konuyu çok kaynaktan araştır, karşılaştır, sentezle; tek sayfa yüzeysel özet değil, kaynaklı derli toplu rapor | arastirma, web, search, web_getir, sentez, kaynak, karsilastirma, rapor, deep research |
| [`dokuman-yaz`](./dokuman-yaz/SKILL.md) | Kod/özellik dokümante et — CODEMAP/docs güncel, kısa docstring, nasıl-çalışır; token-dostu | dokuman, docstring, codemap, docs, aciklama, nasil calisir |
| [`dosya-ara`](./dosya-ara/SKILL.md) | Dosya/metin arama ve bulma (find, grep, ripgrep) | dosya, ara, bul, find, grep, metin, içerik, search |
| [`git-akis`](./git-akis/SKILL.md) | Git/PR disiplini — tek çalışma dalı claude/continue, küçük commit, fetch+merge sonra push, main'e dikkat | git, dal, commit, push, pr, merge, claude continue, surum |
| [`gorev-plani`](./gorev-plani/SKILL.md) | Çok adımlı görevi planla ve yürüt — metodoloji motoru, gözlemle doğrula, eksikse İHTİYAÇ bildir | plan, gorev, metodoloji, method, dogrulama, ihtiyac, adim, otonom |
| [`guvenlik-inceleme`](./guvenlik-inceleme/SKILL.md) | Değişikliğin güvenlik incelemesi — enjeksiyon, sır sızması, SSRF, yetki, güvensiz deserileştirme | guvenlik, security review, enjeksiyon, sir, ssrf, yetki, zafiyet, sizinti |
| [`hata-ayikla`](./hata-ayikla/SKILL.md) | Sistematik hata ayıklama — yeniden üret, daralt, kök neden, en küçük düzeltme, regresyon testi | debug, hata, ayikla, kok neden, yeniden uret, bisect, log, regresyon |
| [`kaggle-is`](./kaggle-is/SKILL.md) | Ağır/uzun işleri Kaggle'a devret — GPU, büyük APK analizi, toplu tarama, model eğitimi | kaggle, apk analiz, androguard, manifest, izin, gpu, ağır, uzun, apk, jadx, apktool, toplu, tarama, eğitim, model, llm, ollama, cpu, ram |
| [`kod-inceleme`](./kod-inceleme/SKILL.md) | Değişen diff'i HATA için incele (kod-kalite yazarken; bu gözden geçirirken) — correctness, kenar durum, regresyon | review, inceleme, diff, hata, bug, correctness, regresyon, test, guvenli |
| [`kod-kalite`](./kod-kalite/SKILL.md) | Kod yazarken/düzeltirken LLM tuzaklarından kaçınma kuralları — varsayımı doğrula, küçük odaklı değişiklik, her değişime test, sessiz sahte başarı yok | kod, kalite, review, test, refactor, hata, basitlik, dogrulama, guvenli degisiklik, evrim, karpathy |
| [`mcp-kur`](./mcp-kur/SKILL.md) | MCP sunucusu/istemcisi kur ve kullan — mcp_hub ile katalog/öner/oluştur; allow listeli, güvenli | mcp, sunucu, istemci, mcp_hub, arac, entegrasyon, allow liste |
| [`paket-yonet`](./paket-yonet/SKILL.md) | Termux paket kurulumu/güncelleme (pkg, pip) | paket, kur, install, güncelle, pkg, pip, kütüphane, bağımlılık |
| [`pdf-isle`](./pdf-isle/SKILL.md) | PDF oku/çıkar/birleştir/böl/doldur — metin+tablo çıkarımı, OCR (taranmış), sayfa işlemleri | pdf, metin cikar, tablo, ocr, birlestir, bol, form, belge |
| [`performans`](./performans/SKILL.md) | Performans iyileştir — önce ölç, darboğazı bul, algoritma/IO düzelt, token/bellek tutumlu | performans, hiz, profil, darbogaz, algoritma, io, bellek, token |
| [`prompt-iyilestir`](./prompt-iyilestir/SKILL.md) | LLM istemini iyileştir — net görev, bağlam, kısıt, çıktı biçimi; ezber değil prensiple düşün | prompt, istem, llm, deepseek, baglam, cikti bicimi, netlik |
| [`rea`](./rea/SKILL.md) | Kaynağı olmayan derlenmiş yazılımı (ikili, paket, Electron/asar, firmware, jar) decompile edip İSPATLI analiz et; REA (Reverse Engineer Anything) yaklaşımı — yetki kapısı, kanıt-önce, sürüm karşılaştırma | rea, tersine, mühendislik, reverse, decompile, decompiler, ikili, binary, asar, electron, firmware, paket, jar, kaynak, çöz, deobfuscate, disassemble, kanıt |
| [`recon-pasif`](./recon-pasif/SKILL.md) | Pasif keşif — subdomain, arşiv URL, sertifika (hedefe dokunmadan) | recon, kesif, subdomain, wayback, crt.sh, pasif, bug bounty, osint |
| [`sadelestir`](./sadelestir/SKILL.md) | Kodu yeniden-kullanım/sadelik/verim için temizle (hata avı DEĞİL) — tekrarı tek yere al, ölü kodu sil | sadelestir, simplify, refactor, tekrar, dry, olu kod, verim, temizlik |
| [`sistem-bilgi`](./sistem-bilgi/SKILL.md) | Cihaz/sistem bilgisi — disk, bellek, CPU, paketler | sistem, bilgi, disk, bellek, ram, cpu, depolama, durum, cihaz |
| [`skill-yaz`](./skill-yaz/SKILL.md) | Bu repoya yeni skill (skills/<ad>/SKILL.md) yazma rehberi — frontmatter name/description/tags, tetikleyici odaklı açıklama, kısa komut gövdesi, agentskills.io uyumu | skill, yetenek, skill.md, frontmatter, olustur, skillbook, agent skills, yaz, yeni skill |
| [`sunum-yap`](./sunum-yap/SKILL.md) | Slayt/sunum (.pptx) üret — tek fikir/slayt, az metin, güçlü başlık, tutarlı tema | pptx, sunum, slayt, deck, tema, baslik |
| [`tablo-excel`](./tablo-excel/SKILL.md) | Excel/CSV (.xlsx) oku/üret/düzenle — formül, biçim, grafik, temizlik; tablo veri çıktısı | xlsx, excel, csv, tablo, formul, veri temizleme, pivot, rapor |
| [`tarayici-oto`](./tarayici-oto/SKILL.md) | Tarayıcı otomasyonu — git/oku/tıkla/yaz, giriş-arkası bilgi (sitelogin), CAPTCHA'yı kullanıcıya devret | tarayici, playwright, otomasyon, giris, login, sitelogin, captcha, scraping, gezinti |
| [`telefon-kontrol`](./telefon-kontrol/SKILL.md) | Termux'ta telefonu kontrol et — bildirim, pano, pil, titreşim, sesli bildirim, fener, konum; ortam.probe telefon yeteneği görünce kullan | telefon, termux, termux-api, bildirim, notification, pano, clipboard, pil, battery, titresim, vibrate, tts, sesli, fener, torch, konum, location |
| [`termux-api`](./termux-api/SKILL.md) | Termux:API araçları — bildirim, pil, konum, SMS, pano, titreşim | termux, bildirim, notification, pil, batarya, konum, sms, pano, clipboard, kamera, titreşim, api |
| [`termux-tema`](./termux-tema/SKILL.md) | Termux arka plan/yazı rengini kalıcı değiştir (tema) | renk, tema, arka plan, background, color, termux ayar |
| [`test-yaz`](./test-yaz/SKILL.md) | İyi test yaz — davranış kilidi, kenar durum, hızlı+hedefli; her değişime test (evrim kapısı şart koşar) | test, pytest, davranis, kenar durum, golden, karakterizasyon, kapsam |
| [`veri-gorsel`](./veri-gorsel/SKILL.md) | Grafik/çizelge/pano üret; doğru grafik türü, erişilebilir renk, net eksen/etiket — çizmeden önce oku | grafik, gorsellestirme, dataviz, chart, pano, renk, svg, rapor, veri |
| [`web-sayfa`](./web-sayfa/SKILL.md) | Tek dosya HTML sayfa/rapor/pano üret — satıriçi stil, koyu/açık tema, telefonda düzgün | html, web sayfa, rapor, pano, artifact, css, tek dosya, responsive |
| [`web-vuln`](./web-vuln/SKILL.md) | Web zafiyet testi ipuçları — SQLi, XSS, header, dizin | web, zafiyet, sqli, xss, header, güvenlik, bug bounty, test, dizin, lfi |
| [`webterm`](./webterm/SKILL.md) | Termux tek arayüz (agent.webterm), canlı git (livesync), oto-çekme (autopull), boşta oto-evrim (idle_evolve) — çalıştırma, ayar, kapatma | webterm, livesync, autopull, idle_evolve, termux, arayüz, canlı git, oto-evrim, sunucu, token, GH_TOKEN |

[Agent Skills]: https://docs.claude.com/en/docs/agents-and-tools/agent-skills
