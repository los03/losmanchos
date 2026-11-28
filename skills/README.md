# Skills

Tembel yüklenen yetenekler. Her biri `skills/<ad>/SKILL.md`: YAML frontmatter
(`name`, `description`, `tags`) + talimat gövdesi. [Agent Skills] biçimiyle uyumlu
(ad: küçük harf/tire, ≤64; description ≤1024). Ajan ilgili skill'i `load_skill(ad)`
ile talep üzerine yükler — hepsi aynı anda prompt'a girmez.

Toplam: **13** skill. Bu dosya üretilir: `python -m agent.skillbook readme`.

| Skill | Ne işe yarar | Etiketler |
|---|---|---|
| [`ag-bypass`](./ag-bypass/SKILL.md) | Ağ/host engelini aşma (Termux) — Tor, proxy, alternatif kaynak | ağ, engel, bloklu, connection reset, tor, proxy, vpn, erişilemiyor, overpass, bypass |
| [`apk-tersine`](./apk-tersine/SKILL.md) | Android APK tersine mühendislik — apktool/jadx/androguard ile manifest, izinler, smali, string/endpoint çıkarımı (yalnızca yetkili/kendi APK'n) | apk, android, tersine, reverse, apktool, jadx, androguard, smali, manifest, dex, decompile, string, endpoint, cert pinning, bug bounty |
| [`dosya-ara`](./dosya-ara/SKILL.md) | Dosya/metin arama ve bulma (find, grep, ripgrep) | dosya, ara, bul, find, grep, metin, içerik, search |
| [`kaggle-is`](./kaggle-is/SKILL.md) | Ağır/uzun işleri Kaggle'a devret — GPU, büyük APK analizi, toplu tarama, model eğitimi | kaggle, apk analiz, androguard, manifest, izin, gpu, ağır, uzun, apk, jadx, apktool, toplu, tarama, eğitim, model, llm, ollama, cpu, ram |
| [`kod-kalite`](./kod-kalite/SKILL.md) | Kod yazarken/düzeltirken LLM tuzaklarından kaçınma kuralları — varsayımı doğrula, küçük odaklı değişiklik, her değişime test, sessiz sahte başarı yok | kod, kalite, review, test, refactor, hata, basitlik, dogrulama, guvenli degisiklik, evrim, karpathy |
| [`paket-yonet`](./paket-yonet/SKILL.md) | Termux paket kurulumu/güncelleme (pkg, pip) | paket, kur, install, güncelle, pkg, pip, kütüphane, bağımlılık |
| [`recon-pasif`](./recon-pasif/SKILL.md) | Pasif keşif — subdomain, arşiv URL, sertifika (hedefe dokunmadan) | recon, kesif, subdomain, wayback, crt.sh, pasif, bug bounty, osint |
| [`sistem-bilgi`](./sistem-bilgi/SKILL.md) | Cihaz/sistem bilgisi — disk, bellek, CPU, paketler | sistem, bilgi, disk, bellek, ram, cpu, depolama, durum, cihaz |
| [`skill-yaz`](./skill-yaz/SKILL.md) | Bu repoya yeni skill (skills/<ad>/SKILL.md) yazma rehberi — frontmatter name/description/tags, tetikleyici odaklı açıklama, kısa komut gövdesi, agentskills.io uyumu | skill, yetenek, skill.md, frontmatter, olustur, skillbook, agent skills, yaz, yeni skill |
| [`telefon-kontrol`](./telefon-kontrol/SKILL.md) | Termux'ta telefonu kontrol et — bildirim, pano, pil, titreşim, sesli bildirim, fener, konum; ortam.probe telefon yeteneği görünce kullan | telefon, termux, termux-api, bildirim, notification, pano, clipboard, pil, battery, titresim, vibrate, tts, sesli, fener, torch, konum, location |
| [`termux-api`](./termux-api/SKILL.md) | Termux:API araçları — bildirim, pil, konum, SMS, pano, titreşim | termux, bildirim, notification, pil, batarya, konum, sms, pano, clipboard, kamera, titreşim, api |
| [`termux-tema`](./termux-tema/SKILL.md) | Termux arka plan/yazı rengini kalıcı değiştir (tema) | renk, tema, arka plan, background, color, termux ayar |
| [`web-vuln`](./web-vuln/SKILL.md) | Web zafiyet testi ipuçları — SQLi, XSS, header, dizin | web, zafiyet, sqli, xss, header, güvenlik, bug bounty, test, dizin, lfi |

[Agent Skills]: https://docs.claude.com/en/docs/agents-and-tools/agent-skills
