# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Tek main — claude/continue ile main birleştirildi; kod grafı (agent/codegraph.py, CODEMAP.md) eklendi
**Dal:** `main` (TEK dal). Yeni uzun ömürlü dal açma; kısa ömürlü PR dalı serbest
**Başladı / güncel:** 2026-11-25 · main birleştirme + kod grafı
**Durum:** YARIM — altyapı ve testler yeşil; ürün/yarım işler aşağıda
**Sonraki ajan girişi (zorunlu sıra):**
1. Clone (token'ı KULLANICI sohbette verir; ASLA commit etme):
   `git clone https://los03:<GH_TOKEN>@github.com/los03/losmanchos.git && cd losmanchos`
   `git remote set-url origin https://github.com/los03/losmanchos.git`
   `git checkout main`
2. `pip install -r requirements.txt` (x86'da deepseek-pow şart)
3. DeepSeek token → yalnızca `state/token` (gitignore), chmod 600; çıktıya/loga/commit'e YAZMA
4. `python -m pytest -q` ve `python test_offline.py` — kırık bırakma
5. Canlı dene: `DeepSeekClient().complete("...")` çalışmalı; sahte yanıtla "test ettim" deme
6. Push: `git push https://los03:<GH_TOKEN>@github.com/los03/losmanchos.git main` (force YOK) sonra remote'u token'sız bırak
7. force-push / filter-repo / dal silme YOK (kullanıcı onayı olmadan)

**Yapıldı (özet):**
- Path traversal: `method._exec_file` work_dir kilidi + `tests/test_method_filepolicy.py`
- Offline `.bak` beklentisi senkron (bak kapalı, git rollback)
- Canlı DeepSeek: oturum + complete doğrulandı; x86 PoW = deepseek-pow
- Canlı git akışı: `scripts/gitlive.sh "mesaj" [dosya...]` (add→commit→pull --rebase→push, force yok, token yalnız GH_TOKEN env) + `tests/test_gitlive.py` (4 eşzamanlı ajan)
- **feature_transplant → evrim:** `EvolutionMixin._horizontal_gene_once` + `state/hgt_queue.txt` (yerel yol veya owner/name); stall≥1 iken `evolve_generations` bir kez HGT dener; başarıda `accept_generation` (CLI /edin ile aynı soyağacı). Testler: `test_hgt_*`
- **client net-wait kenar:** `DeepSeekClient.complete` artık ConnectError/NetworkError/OSError'da `tools.net.wait_online` (boş LLM yok). Testler: `test_complete_ag_*`
- Kaggle: `agent/kaggle_job.py` (ping/run/status, `--file` ile özel dataset), `tools/kaggle_tools.py` (kaggle_ping/kaggle_run/kaggle_apk), `skills/kaggle-is`. Kimlik GitHub Actions secret'ında (KAGGLE_USERNAME, KAGGLE_KEY, DEEPSEEK_TOKEN); repoya YAZMA.
- Kaggle ölçüm: 4 CPU / 31 GB RAM; GPU ve İNTERNET yok (hesapta telefon doğrulaması eksik) → kernel'de pip çalışmaz.
- CI `live` workflow'u: `.github/live-trigger` değişince çalışır, sonuç commit yorumuna yazılır (loglar indirilemez). Yavaş Kaggle APK adımı yalnız commit mesajında köşeli parantezli kaggle anahtar sözcüğü varsa çalışır.
- **Termux'a bağımlılığı azaltma:** `scripts/termux_kurulum.sh` (tek seferlik: token'ı `~/.git-credentials`'a yazar, `credential.helper store` ayarlar — bundan sonra `git pull`/`push` ve `scripts/*.sh` komutlarında token hiç yazılmaz) + `scripts/tetikle.sh` (live CI'ı tek komutla tetikler, `[kaggle]` etiketiyle APK analizi de). README'ye mimari (esas iş git'te, Termux yalnız bağlantı/dosya) + dizin yapısı tablosu eklendi. Test: `tests/test_termux_scripts.py`.
- **APK inbox akışı (Termux yalnız gönderir):** `scripts/apk_gonder.sh /yol/x.apk` → `inbox/` + gitlive push → `.github/workflows/apk.yml` androguard ile analiz eder → `reports/<ad>.json` commit + commit yorumu. Uçtan uca doğrulandı (sample.apk, run success). Testler: `tests/test_apk_inbox.py`. GitHub 95 MB üstü APK reddedilir.
- CI `Test` (py3.11) yeşil: config /sdcard toleransı + f-string backslash düzeltmesi.
- pytest 855, offline 15/15; canlı complete bu oturumda DOĞRULANMADI (sandbox DNS deepseek'e kapalı)

**AÇIK (öncelik sırası — sonraki ajan bunları işlesin):**
1. ~~claude/continue → main~~ YAPILDI (birleştirildi). Eski claude/* dalları silinsin mi? KULLANICI KARARI
2. Git geçmişinde `state/token` + apk/jar şişkinliği → filter-repo sadece kullanıcı onaylarsa
3. Guard LLM onarımı gerçek DeepSeek ile uzun canlı doğrulama
3b. Kaggle APK analizi (`agent/kaggle_apk.py`) ERTELENDİ: wheel'leri dataset ile çevrimdışı gönderme denendi, kernel'de HÂLÂ ERROR (androguard kurulamıyor; `--no-index` çıktısı loglanmıyor). Betik artık pip çıktısını (`[diag] pip ...`) ve dataset dizin listesini (`[diag] /kaggle/input`) yazdırıyor + regresyon testi; sıradaki adım: `[kaggle]` commit'iyle kernel'i çalıştırıp CI yorumundaki bu satırlardan hatayı oku. GPU için Kaggle'da telefon doğrulaması gerekir.
4. Büyük metotlar: `run()` / kalan bölünmeler (entegrasyon testi ile)
5. download/ + download_denizli/ ayrılması bilinçli ertelendi — DOKUNMA
6. Hakem dosyaları (guard, selfheal, evolution_gate, test_runner, CONFIG.judge_files): değiştirmeden önce kullanıcıya göster
7. **Kod grafı:** işe başlamadan `python -m agent.codegraph find <kelime>` / `show <dosya>` / `impact <dosya>`; tüm dosyaları okuma. Commit öncesi `python -m agent.codegraph build` (CODEMAP.md yenilenir).
8. KULLANICI KARARI: route_gate.py / distill.py / router.py CONFIG.judge_files'a eklensin mi? (eklenirse evrilen ajan değiştiremez)
9. fixes-on-main'deki method.py iyileştirmeleri elle taşınmalı (kör merge 'veri uydurma yasağı'nı siler)
10. train-pipeline/stream-and-e2e/trace-collect/guard-monotonic dalları ölü olabilir — silinsin mi? KULLANICI KARARI
11. Kaggle selftrain hattı (agent/selftrain.py) gerçek hesap+GPU ile DENENMEDİ, yalnız sahte CLI ile test edildi

**Notlar (tarihsel, kapatılmamış maddeler özeti):**

<!-- önceki uzun notlar Geçmiş'te ve git log'da; yukarıdaki AÇIK listesi kaynak doğruluk -->
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)
