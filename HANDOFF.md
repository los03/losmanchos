# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Tek main — claude/continue ile main birleştirildi; kod grafı (agent/codegraph.py, CODEMAP.md) eklendi
**Dal:** `claude/continue` (TEK aktif dal; main korumalı, yalnız birleşmeyle ilerler). Kod ajanı main'e doğrudan push ETMEZ; main yalnız claude/continue → main birleşmesiyle ilerler (kullanıcı PR'ı veya `git checkout main && git merge --ff-only origin/claude/continue && git push`). Yeni claude/* dalı AÇILMAZ. Eski dallar ARŞİV: dokunulmaz, silinmez (hiçbiri main'e ancestry ile birleşmiş değil; silmek commit kaybettirir). Force-push/filter-repo yok. İstisna: `scripts/gitlive.sh` (inbox/live-trigger, CI tetik dosyaları) main'e yazmaya devam eder — kod değil.
**Başladı / güncel:** 2026-11-25 · main birleştirme + kod grafı
**Durum:** YARIM — altyapı ve testler yeşil; ürün/yarım işler aşağıda
**Sonraki ajan girişi (zorunlu sıra):**
1. Clone (token'ı KULLANICI sohbette verir; ASLA commit etme):
   `git clone https://los03:<GH_TOKEN>@github.com/los03/losmanchos.git && cd losmanchos`
   `git remote set-url origin https://github.com/los03/losmanchos.git`
   `git checkout claude/continue`
2. `pip install -r requirements.txt` (x86'da deepseek-pow şart)
3. DeepSeek token → yalnızca `state/token` (gitignore), chmod 600; çıktıya/loga/commit'e YAZMA
4. `python -m pytest -q` ve `python test_offline.py` — kırık bırakma
5. Canlı dene: `DeepSeekClient().complete("...")` çalışmalı; sahte yanıtla "test ettim" deme
6. Push: `git push https://los03:<GH_TOKEN>@github.com/los03/losmanchos.git claude/continue` (force YOK, main'e doğrudan YOK) sonra remote'u token'sız bırak
7. force-push / filter-repo / dal silme YOK (kullanıcı onayı olmadan)

**Yapıldı (özet; ayrıntı `git log`):**
- Tek main: claude/continue + main birleşti; dal başına dağınıklık bitti
- Kod grafı: `agent/codegraph.py` + `CODEMAP.md` (artımlı; `find/show/impact/orphans/build`)
- Güvenlik: method path-traversal kilidi, `.bak` yok (git rollback), hakem dosyaları korumalı
- Altyapı: canlı git akışı `scripts/gitlive.sh`, Kaggle (`kaggle_job`, selftrain), APK inbox CI, Termux tek seferlik kurulum
- Temizlik: ölü dosyalar silindi (app.py, ses.html, backup.sh, tools/test_deneme.py, tools/memory.py, scripts/oneoff)
- Sinir ağı hattı DOĞRULANDI (Actions `selftrain-smoke`, CPU/0.5B): LoRA->merge->GGUF->Q4->llama-cli çıkarım yeşil. Bulunan/düzeltilen: tokenizer `extra_special_tokens` liste/dict sürüm kayması; llama.cpp commit'i ve trl/peft/datasets/accelerate/gguf sürümleri sabit. Her pazartesi otomatik koşar. HÂLÂ gerçek Kaggle GPU + gerçek veriyle (>=200 'good' örnek) DENENMEDİ.
- Eğitim hazırlığı: `python -m tools.distill progress` -> eğitime girecek (tekrarsız) satır / 200 çubuğu. Repodaki trace'te 4 çağrı, 0 good; gerçek veri kullanıcının cihazında.
- 2026-11-25 (CPU/veri): `run-agent-batch.yml` (scripts/batch_tasks.txt, 63 görev; inputs offset/count; TEK job, agent-work'e veri biriktirir) ve `train-cpu.yml` (GPU'suz: kaggle_train_kernel.py'yi Actions CPU'sunda koşar; eşik 200 satır, altında EĞİTMEZ; dry_run=true eşiği atlar ama release'e KOYMAZ, 0 satırda hiç eğitmez). Testler: tests/test_batch_workflows.py. DENENDİ: train-cpu dry_run gerçek veride 0 satır olduğu için eğitime girmedi (hat zaten selftrain-smoke ile yeşil). Batch ilk koşu (offset 0, count 30) başlatıldı; sonucu `python -m tools.distill progress` / commit yorumundan oku.
- SONRAKİ: batch'i offset 30 ve sonrası için tekrar koş (liste bitince yeni görevler ekle); 'good' >= 200 olunca train-cpu'yu dry_run=false koş. Kullanıcı kararı bekleyen: judge_files'a route_gate/distill/router eklensin mi; eski claude/* dalları silinsin mi. Yapılmadı: Kaggle androguard (CI'da analiz önerilir), method.py elle taşıma, run() bölme, bulutta route_gate değerlendirmesi.
- 2026-11-26 (denetim oturumu): main 16c5086 üzerinde pytest 1034 geçti/1 atlandı, test_offline 15/15. Açık iş durumu: (1) CPU hattı = train-cpu.yml, TAMAM; (2) veri: agent-work'te eğitime giren 36/200 satır, çağrıların %93'ü kota yüzünden boş/başarısız, bir sonraki toplama cron'u 20:30 UTC (kota yokken elle tetikleme boşa gider); (3) APK analizi CI'da çalışıyor (apk.yml -> reports/app.json, 34 izin), Kaggle androguard yolu artık gereksiz; (4) judge_files genişletildi, TAMAM; (6) method.py orientation taşıması, TAMAM. KALAN: 'good' >= 200 olunca train-cpu dry_run=false; (8) route_gate bulut değerlendirmesi eğitilmiş los.gguf bekliyor (model yokken denenemez, yazılmadı); (7) run() bölme; (5) eski claude/* dalları (ci-check, train-pipeline, stream-and-e2e, trace-collect, guard-monotonic vb.) silme kararı KULLANICIDA, dal silinmedi. Not: eski testlerin gerçek skills/'e bıraktığı oto-* artıkları conftest ile engellendi; yerel kopyada oto-deneme-gorevi/oto-görev varsa silin (selfcheck kırmızı olur).
- MİMARİ KURAL: cihazda HİÇBİR ŞEY çalışmaz; her şey GitHub Actions / Kaggle / dev ortamında. Veri `agent-work` dalında `lineage/` altında birikir (`scripts/persist_data.sh`: state/->lineage/, gizli anahtar kalıbı varsa dosya atlanır). `train-cloud.yml` (2 saatte bir + elle): `scripts/cloud_train.py` eğitim durum makinesini tek adım ilerletir, model GitHub release'ine gider. Kapı (route_gate) değerlendirmesi bulutta HENÜZ YOK.
- Git akışı: `scripts/gitlive.sh` varsayılan `main`; kod değişikliğinde pytest kapısı (kırmızı -> push yok, çıkış 4; `LOS_GATE=0` ile atlanır; yalnız inbox/live-trigger kapısız).
- Yetenekler (skill/kod grafı/gözlem/strateji) canlı denetimi: `python -m agent.capabilities` (CI'da `caps`, terminalde `/yetenek`). Ana motor `context_pack` ile YETENEKLERİM bloğunu + eşleşen skill gövdesini görür; skill eşleşmesi Türkçe ek/İ-I uyumlu; oto-* çöp skill'ler (echo-only) prompt'a girmez; testler gerçek skills/'e yazmaz (tests/conftest.py). Damıtma: `_run_task` sarmalayıcısı görevi her çıkışta kapatır; 'good' yalnız `HÜKÜM: TAMAMLANDI` ile yazılır.
- Öğrenme kalıcılığı: `persist_data.sh` artık `strategies.json` + oto-skill'ler (çöp/gizli süzülür, `lineage/skills/`) + gözlem deposu (`lineage/observations.jsonl`, son 2000, gizli satırlar atlanır) taşır (`scripts/persist_learning.py`). Önceden CI'da state/ kaybolduğu için strateji hep 0'dı. Strateji eşleşmesi Türkçe ek uyumlu.
- Veri gerçeği (agent-work, 11-25): 919 çağrının %93'ü başarısız/boş (18:00 sonrası kota bitti, 761 ardışık hata); eğitime giren 36 satır. Artık: boş çağrı satırları sıkıştırılır (system atılır, prompt 200 kr, `err` nedeni yazılır; 5.6→0.9 MB), `persist_data.sh save` bunu yapar; `distill progress` başarısız oranını gösterir; batch workflow'unda kota devre kesici (bu koşuda ardışık 8+ hata = kalan görevler atlanır, `tools.distill streak --since`). Gerçek ilerleme için kota günlerinde veri toplanamaz: cron kota sıfırlanınca (20:30 UTC) çalışır.
- Cihaz testi: `apk-smoke` workflow'u (elle tetik; emülatörde kur/aç/çökme/monkey).
- Not: Actions job logu sandbox'tan indirilemez (blob domain kapalı) -> workflow'lar özeti commit yorumuna yazar.
- Durum: pytest 1356, offline 15/15. Canlı DeepSeek `complete` sandbox'ta DOĞRULANMADI (DNS kapalı; Actions'tan dene)

**ŞİMDİKİ PLAN (oturum yarım kalırsa BURADAN devam; bitenleri [x] yap, her adım ayrı commit+push):**
- [x] P1 `prompt_refine` varsayılanı kapalı (LOS_REFINE=1 ile açılır) + test (tests/test_refine_default.py)
- [x] P2 `SYSTEM_BASE` 10.7K→8.1K kar (tekrarlar birleşti, çift süslü örnekler düzeldi) + tests/test_system_prompt_lean.py
- [x] P3 registry: araç olmayan yardımcıları (net/distill/meter) LLM araç listesinden çıkar
- [x] P4 `agent.codegraph build` + CODEMAP commit, HANDOFF'u kapat (`done`)
**DEVAM PLANI (2026-11-26, kod ajanı; token biterse SONRAKİ LLM BURADAN devam — ilk [ ] maddesinden):**
Giriş: `git clone` (token'ı kullanıcı verir) → `git checkout claude/continue` (kullanıcı promptu bu dalı istiyor; main'e doğrudan push YOK, force YOK) → `pip install -r requirements.txt` → `state/token` (gitignore) → `python -m pytest -q` + `python test_offline.py` yeşil mi bak → `git log --oneline -8` ile hangi maddenin bittiğini doğrula.
Yöntem (her madde): ÖNCE karakterizasyon/kilit testi yaz ve eski kodda geçir → sonra böl/düzelt → hedefli test → `python -m agent.codegraph build` → tam pytest + offline → HANDOFF'ta [x] yap → commit + push (token yalnız push komutunda; sonra `git remote set-url origin https://github.com/los03/losmanchos.git`). Canlı DeepSeek sandbox'ta DNS kapalı: "test ettim" deme, "denenmedi" yaz.
- [x] P5a `losmanchos.handle_command` bölündü (tests/test_handle_command.py)
- [x] P5b `parse_bb_request` (tests/test_bb_parse.py)
- [x] P5c `_legacy_setup` + yardımcılar (tests/test_loop_legacy_helpers.py)
- [x] P5d `_evo_gather` + yardımcılar (tests/test_evo_helpers.py)
- [x] P6 evrimdeki ölü `state._recent_tools` bloğu silindi; AST/symtable "tanımsız isim" kapısı tests/test_no_undefined_names.py (agent/*.py, tools/*.py, kök modüller; 112 dosya temiz). Kapı GERÇEK hata buldu: `_initial_prompt` tanımsız `user_message` kullanıyordu (NameError yutuluyordu) → context_pack legacy TASK prompt'una hiç girmiyordu; `state.request` ile düzeltildi (tests/test_initial_prompt_context.py).
- [x] P7 `_run_evolution` bölündü (315→146 satır): `_evo_self_edit` (+`_evo_apply_edit`/`_evo_edit_full_content`/`_evo_verify_patch`/`_evo_edit_reason`) ve `_evo_done`; önce karakterizasyon (tests/test_evo_self_edit_done.py, eski kodda 18/18). Bölerken GERÇEK hata bulundu+düzeltildi: content modunda salt ekleme/silme yamaya çevrilemeyip sessizce "OK" sayılıyordu (commit'siz yalan başarı); çok bloklu yama ortada patlayınca dosya yarım kalıyordu → artık reddedilir / orijinale döner (+2 regresyon testi).
- [x] P8 `_legacy_task_loop` 457→116 satır: dallar `_lt_inline_tool/_lt_done/_lt_chat/_lt_tool/_lt_command` metotlarına çıktı (dönüş `(eylem, değer)`: continue|break|return). Önce 27 senaryoluk kilit (tests/test_legacy_loop_branches.py) eski kodda yeşil yazıldı. Kalan büyükler: `_lt_command` (125), `_lt_done` (98), `_lt_chat` (88) — istenirse hata-ipucu/özet bloğu ayrı çıkarılır
- [x] P9 `_run_bugbounty_shortcut` 214→103: `_bb_recon`, `format_scan_findings` (saf, modül düzeyi), `_bb_report`, `_bb_reach_plan`, `_bb_interpret` çıktı. Önce 12 senaryoluk kilit (tests/test_bb_shortcut_branches.py; eski kodda yeşil). Hedef-yetki kapısı (hedef yoksa tarama YOK) dokunulmadı
- [ ] P10 KISMEN: [x] `parser.classify` 182→25 (10 sıralı `_st_*` aşaması + `_STAGES`; ALTIN KAYIT kilidi tests/golden/parser_classify.json 89 vaka, eski kodda üretildi — yeni dallar eklenirse korpusa vaka ekle). KALAN: `executor.run` (199 satır; komut yürütme/güvenlik yolu: önce sahte subprocess ile karakterizasyon) ve `method.run` (170; tests/test_method*.py var). Aynı yöntem: önce kilit, sonra böl
**HERMES AGENT ÖZELLİK İÇE AKTARIMI (Nous Research Hermes Agent esinli; kullanıcı seçimi bende; her aşama ayrı commit+push):**
- [x] H1 küratörlü kalıcı bellek: `agent/curated_memory.py` (MEMORY.md/USER.md/SOUL.md; sınırlı boyut, gizli+enjeksiyon reddi, bütçe-dışı en başa prompt bloğu), `tools/curated_memory_tools.py` (`memory_manage`), persist_learning `_mem_save/_mem_restore` (tests/test_curated_memory.py)
- [x] H2 `session_search` + `session_recall` araçları (tools/session_tools.py; obsstore FTS5, task_begin yankısı elenir, gizli anahtar maskelenir; tests/test_session_tools.py)
- [x] H3 proje bağlam dosyaları: `agent/context_files.py` (.losmanchos.md > AGENTS.md; CLAUDE.md bilerek yüklenmez; HTML yorumu+görünmez karakter atılır, gizli/enjeksiyon varsa dosya tümden ENGELLENİR; 1500 kr; context_pack bütçe dışı, bellekten sonra) (tests/test_context_files.py)
- [x] H4 cron zamanlayıcı: `agent/cron.py` (5 alanlı cron/`every 2h`/`daily HH:MM`, UTC, ≥15 dk aralık, ≤20 iş, yakalama tipi vade; ajanın eklediği iş KAPALI başlar → `python -m agent.cron enable ID`), `tools/cron_tools.py` (`cron_manage`), `.github/workflows/cron-tick.yml` (30 dk; vadesi gelen yoksa pip/token kurmadan çıkar), persist PAIRS += cron_jobs/cron_results (tests/test_cron.py, test_cron_workflow.py). DENENMEDİ: workflow'un Actions'ta gerçek koşusu (sandbox'ta yok) — ilk koşuyu workflow_dispatch ile izle.
- [x] H5 `doctor`: `agent/doctor.py` (13→14 denetim, H6 ile toolset eklendi: python/bağımlılık/state/token izni/git remote'ta gömülü kimlik/.gitignore/bellek/bağlam dosyası/cron/araçlar/skill/kod grafı/bağlam paketi; `--net` DNS; token içeriği asla yazılmaz; hata varsa çıkış 1), `python -m agent.doctor` ve sohbette `/doktor` (tests/test_doctor.py)
- [x] H6 toolset sistemi: `agent/toolsets.py` (7 küme + core/all; `LOS_TOOLSETS=core,memory`; boş/all=kısıtsız; bilinmeyen ad ToolsetError), `tools/registry.py` list_tools/call süzgeci (bozuk env FAIL-CLOSED: hiç araç görünmez; doctor+capabilities `respect_toolsets=False`), doctor `toolset` denetimi (14 denetim), `/araclar` + `python -m agent.toolsets [show KÜME]`. KİLİT: registry'deki her araç bir kümede olmalı → yeni araç ekleyince `agent/toolsets.py`'ye ata (tests/test_toolsets.py)
- [x] H7 `skill_manage`: `agent/skillbook.py` create (var olanı EZMEZ)/patch (old tam 1 kez; sonuç geçersizse hiçbir şey yazılmaz)/delete (dizinde SKILL.md dışı dosya varsa reddeder), agentskills.io ad kuralı (`valid_name`: küçük-harf-tire ≤64), frontmatter name==dizin + description ≤1024 + gövde dolu, gizli anahtar/enjeksiyon taraması (curated_memory regex'leri), yol geçişi+symlink kaçışı kilidi; `tools/skill_tools.py::skill_manage(action=create|patch|delete)`, `skills` kümesinde; tests/conftest.py izolasyonu create/patch/delete'i de geçici dizine yönlendirir (tests/test_skill_manage.py, 21 test). Eski `save_skill` DEĞİŞMEDİ (oto-skill hattı kullanıyor)
Not: Hermes'in repoda izi YOKTU (git geçmişi tarandı); liste Hermes README'sinden çıkarıldı, kod sıfırdan yazıldı, Hermes kodu kopyalanmadı.

H1–H7 BİTTİ. Sonraki iş: DEVAM PLANI P8–P10 (refaktör) ve H4 workflow'unun Actions'ta ilk gerçek koşusu (workflow_dispatch). Bitirince: "Açık oturum"u güncelle; kullanıcı kararı bekleyenleri (dal politikası, eski claude/* dalları, filter-repo) değiştirme.

TUZAK: testte `importlib.reload(config)` YASAK — CONFIG değişir, bazı testler gerçek depoya `git reset --hard los-good` atar (yerel kopya bozulur). Config'i alt süreçte dene.
Kural: her adımdan önce `git pull --ff-only`, sonra `python -m pytest -q` yeşil olmadan push YOK.


**2026-11-26 (kod ajanı, sandbox):** `claude/continue` uzakta YOKTU (main'den açıldı; HANDOFF 'tek dal main' diyordu, kullanıcı promptu claude/continue dedi — hangisi kalacak KULLANICI KARARI). pytest yeşil, offline 15/15. Canlı DeepSeek sandbox'ta DOĞRULANMADI (DNS kapalı). `/status` ikinci takma adı ölü koddu (ilk dal status_bar yakalıyor) → `/durum` tek isim.

**Oturum disiplini:** CLAUDE.md → «AJAN OTURUM DİSİPLİNİ» (tek ağaç, hedefli test, poll yok).

**Canlı (2026-11-25 ~20:40 UTC) — genel bağlam paketi:**
- `agent/context_pack.py`: skill + codegraph + strategy + obsstore (superpowers/claude-mem esinli)
- MethodRunner + legacy TASK + evrim; yalnız EVOLUTION değil
- Görev başı/sonu obsstore kaydı (task observer)

**Canlı (2026-11-25 ~20:30 UTC) — codegraph ajanın içinde:**
- `codegraph.prompt_context` / `impact_text` API
- EVOLUTION promptuna kod grafı gömülür; self_edit sonrası etki satırı
- Kazanç: daha az kör dosya okuma, doğru komşu/test seçimi

**Canlı (2026-11-25 ~20:25 UTC):**
- LocalClient: `session_id` + `create_session` (losmanchos çökmesi giderildi)
- losmanchos: LocalModelError/uyumlu hatalar yakalanır; DeepSeek’e sessiz düşmez
- loop: bugbounty kısa devrede `_distill_end` (etiket sızıntısı kapatıldı)

**Canlı (2026-11-25 ~20:20 UTC) — GPU hariç yetki:**
- [x] `judge_files` += route_gate, router, tools/distill (evrim dokunamaz)
- [x] method.py: orientation_only (ls/pwd kanıt değil) — fixes-on-main’den güvenli taşıma
- [x] DeepSeek batch yok; train-cpu dry_run ayrı
- Dal silme / filter-repo yapılmadı (force kuralları)

**Canlı (2026-11-25 ~20:10 UTC) — DeepSeek atlandı:**
- DeepSeek batch iptal; kota/boş cevap yolu bir kenara
- `LOS_PROVIDER=local` → LocalClient, DeepSeek fallback YOK
- train-cpu dry_run: `--include-unknown` ile biraz daha satır; release hâlâ good≥200
- Offline eğitim: mevcut ~36–52 satırla dry_run GGUF hattı

**Canlı (2026-11-25 ~19:45 UTC):**
- DeepSeek **çalışıyor** (kota mesajı geçiciymiş; probe + batch OK)
- Kök neden: 49/57 "good" görevde TÜM cevaplar boş → usable 36’da sıkışmıştı
- `mark_good` artık içerikli LLM cevabı yoksa good yazmıyor
- Batch + train-cpu kuyrukta; veri toplamaya devam

**Canlı (2026-11-25 ~19:25 UTC):**
- 2. batch success ama DeepSeek kota: usable **hâlâ 36/200** (good çağrı 211, çoğu kısa/boş)
- agent-work `d04cc2f` lineage push OK
- batch workflow: günlük `cron 30 20 * * *` (kota sonrası otomatik toplama)
- Asıl eğitim (release) için 200 usable şart; dry_run GGUF yolu kanıtlandı

**Canlı devam (2026-11-25 ~19:15 UTC):**
- train-cpu dry_run **BITTI**: Qwen2.5-0.5B → Q4_K_M GGUF (398MB, 907s) rows=36
- run-agent.yml batch ile aynı: kod main, push yalnız lineage
- distill export: rate-limit/kısa hata cevapları elendi
- batch_tasks +15 çeşit (78 satır)
- Veri hâlâ 36/200; DeepSeek kota 2026-11-26 20:00 — ek batch denenecek

**Canlı (2026-11-25 ~18:53 UTC):**
- Batch `45676648498` success: distill labeling çalışıyor → progress **36/200 usable**, **112 good** çağrı (17 görev etiketi), 158 toplam çağrı
- agent-work commit `10ad3a8` lineage push OK (yalnız lineage)
- DeepSeek rate-limit: sıfırlanma 2026-11-26 20:00 — o zamana kadar ek batch sınırlı fayda
- train-cpu dry_run tetiklendi (Qwen2.5-0.5B, mevcut 36 satır, release yok)
- Tek run-agent doğrulama kuyrukta/çalışıyor

**Bu oturumda (2026-11-25 gece):**
- [x] Damıtma etiketi eksikti: `loop.py` begin/mark_good/end_task bağlandı (227 çağrı 0 good sorununu çözer)
- [x] `run-agent-batch`: agent-work'e yalnız lineage push; workflow dosyası çakışması giderildi; token maskeleme düzeltildi
- [x] `train_lora.py` CPU merge dtype (float32)
- [x] Batch tetiklendi (run yeni). Veri birikince train-cpu dry_run denenebilir

**AÇIK (öncelik sırası — sonraki ajan bunları işlesin):**
1. ~~Dal politikası~~ KARARA BAĞLANDI (2026-11-26): tek aktif dal claude/continue, main'e yalnız birleşme; eski claude/* dalları arşiv, silinmez
2. Git geçmişi şişkinliği → filter-repo: kullanıcı temizlik istemedi, YAPILMAZ
3. Guard LLM onarımı gerçek DeepSeek ile uzun canlı doğrulama
3b. Kaggle APK analizi (`agent/kaggle_apk.py`) ERTELENDİ: wheel'leri dataset ile çevrimdışı gönderme denendi, kernel'de HÂLÂ ERROR (androguard kurulamıyor; `--no-index` çıktısı loglanmıyor). Betik artık pip çıktısını (`[diag] pip ...`) ve dataset dizin listesini (`[diag] /kaggle/input`) yazdırıyor + regresyon testi; sıradaki adım: `[kaggle]` commit'iyle kernel'i çalıştırıp CI yorumundaki bu satırlardan hatayı oku. GPU için Kaggle'da telefon doğrulaması gerekir.
4. Büyük metotlar: `losmanchos.handle_command` kısmen bölündü (/exit,/edin,/upgrade → `_cmd_*`, tests/test_handle_command.py kilit testi; 197→140 satır). Kalan en büyükler: `loop._legacy_task_loop` (545→458; hazırlık `_legacy_setup` + saf yardımcılar `is_repeat_request/extract_task_target/cap_plan`'e çıkarıldı, tests/test_loop_legacy_helpers.py; kalan: 435 satırlık while döngüsü — paylaşılan yerel durum (empty_count/_stall/_last_sig) yüzünden önce adım gövdesini karakterize et), `loop_evolution._run_evolution` (432→366; bağlam toplama `_evo_gather` + `wants_web_search/compute_evo_max` çıkarıldı, tests/test_evo_helpers.py; kalan: 290 satırlık tur döngüsü.), `loop_bugbounty._run_bugbounty_shortcut` (≈215; hedef/test ayrıştırma `parse_bb_request`'e çıkarıldı, tests/test_bb_parse.py; kalan: recon, rapor, LLM analiz blokları) — önce karakterizasyon testi, sonra böl
5. download/ + download_denizli/ ayrılması bilinçli ertelendi — DOKUNMA
6. Hakem dosyaları (guard, selfheal, evolution_gate, test_runner, CONFIG.judge_files): değiştirmeden önce kullanıcıya göster
7. **Kod grafı:** işe başlamadan `python -m agent.codegraph find <kelime>` / `show <dosya>` / `impact <dosya>`; tüm dosyaları okuma. Commit öncesi `python -m agent.codegraph build` (CODEMAP.md yenilenir).
8. ~~route_gate/distill/router → judge_files~~ YAPILDI
9. ~~fixes-on-main method orientation_only~~ YAPILDI (güvenli parça; kör merge yok)
10. ~~ölü dallar~~ KARARA BAĞLANDI: silinmez (hiçbiri main'e birleşmemiş), arşiv
11. Kaggle selftrain hattı (agent/selftrain.py) gerçek hesap+GPU ile DENENMEDİ, yalnız sahte CLI ile test edildi

<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)
