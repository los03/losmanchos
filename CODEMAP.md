# CODEMAP (otomatik, elle düzenleme)

Düğüm başına 1 satır: `dosya (satır) ←kullanan sayısı — özet`. 🔒 = hakem dosyası (ajan değiştiremez).
Ayrıntı/bağlantı için dosyayı açma: `python -m agent.codegraph show|impact|find ...`. Yenile: `build`.

## (kök)
- config.py (159) ←63
- guard.py🔒 (374) ←0 LOS bekçisi: losmanchos.py'yi alt süreçte çalıştırır, çökerse programı
- losmanchos.py (626) ←1
- selfheal.py🔒 (277) ←2 Genel kendi-kendini-onaran görev motoru
- setup.py (4) ←0

## agent
- about.py (27) ←1 Projeyi sade dille anlatan /hakkinda metni (kullanıcı kafası karışınca
- acceptance.py (161) ←2 Kabul kapısı (acceptance gate) — evrim için "önce kriter, sonra doğrul
- analyzer.py (184) ←2 LLM tabanlı analiz — sabit kategori yok, her seferinde yorum
- apk_navigator.py (285) ←0 APK navigator — büyük decompile dizininde hedefli gezinme
- apk_tools_v2.py (256) ←1 APK düzenleme — 3 kritik araç: overview, read_snippet, edit_snippet
- ask_user.py (177) ←1 Kullaniciya seçenekli soru sor — gorev sonunda takilinca
- async_exec.py (58) ←0 Async executor — paralel komut
- autopilot.py (564) ←3 Otopilot + ortak görev panosu — GİT = SUNUCU
- bugbounty.py (534) ←3 Bug bounty odaklı analiz — web, api, android, recon
- capabilities.py (171) ←2 Canlı yetenek envanteri + öz-denetim
- claude_client.py (159) ←1 Claude Code (claude CLI) tabanlı LLM istemcisi — DeepSeek'e alternatif
- client.py (480) ←14
- code_memory.py (103) ←2 Kod evrim hafızası — başarılı patch'ler, desenler
- codegraph.py (395) ←3 Kod grafı: her .py dosyası bir DÜĞÜM, importlar KENAR
- commands_help.py (29) ←1 Komut referansı (/komutlar): tüm slash komutları tek bakışta
- compaction.py (85) ←2 Oturum özetleme (compaction): uzun konuşmalarda bağlamı sıkıştır
- consistency.py (63) ←0 Self-consistency — 3 yaklaşım, en tutarlısı
- context.py (74) ←2
- context_files.py (67) ←2 Proje bağlam dosyaları (Hermes 'context files' esinli): .losmanchos.md
- context_pack.py (116) ←5 Görev bağlam paketi (superpowers + claude-mem + graphify esinli)
- cron.py (350) ←3 Zamanlanmış görevler (Hermes 'cron scheduler' esinli) — cihazda daemon
- crtcache.py (28) ←2 crt.sh sonuc onbellegi: recon_crtsh ve scan_subdomains ortak kullanir
- curated_memory.py (173) ←6 Küçük, küratörlü kalıcı bellek + SOUL persona (Hermes Agent'taki MEMOR
- dashboard.py (185) ←0 Canlı GRAF panosu — yalnız stdlib. `python -m agent.dashboard [port]`
- diary.py (89) ←3 Oturum günlüğü (diary) — oturumlar ARASI kalıcı hafıza
- doctor.py (241) ←1 Kurulum/sağlık tanısı (Hermes 'doctor' esinli): `python -m agent.docto
- domains/__init__.py⚡ (76) ←0 Domain registry — otomatik keşif
- domains/bugbounty/__init__.py⚡ (99) ←0 Bug bounty domain eklentisi
- durum.py (81) ←0 Tek komutla kısa durum özeti (token tasarrufu): python -m agent.durum
- errfix.py (126) ←1 Komut hatasi siniflandirma + kendini onaran calistirma
- events.py (33) ←1 Event bus — plugin'ler her şeyi dinleyebilir
- evolution_engine.py (220) ←5 Evrim motoru: FITNESS (uygunluk skoru) + VERSİYON SOYAĞACI (nesiller)
- evolution_gate.py🔒 (33) ←1 Kullanıcı onay kapısı. Terminal + bildirim
- evolution_intent.py (79) ←0 Evrim niyeti tespiti — LLM'e sorar, kalıp kullanmaz
- executor.py (550) ←6
- expert.py (190) ←3 LLM'den alan uzmanligi al — ezber yok, liste yok
- ext_loader.py⚡ (82) ←4 Edinilen özellikler (feature_transplant → agent/ext_*.py) keşif + çağr
- feature_transplant.py (263) ←3 Yatay gen aktarımı: GitHub deposundan TEK, kendi kendine yeten fonksiy
- file_map.py (95) ←2 Buyuk dosyalar icin otomatik harita: fonksiyonlar, siniflar, araliklar
- git_analyzer.py (109) ←1 Git gecmisi ve kod tabani analizi — ajanin kendini gelistirmesi icin
- handoff.py🔒 (175) ←2 Oturumlar arası devir notu: HANDOFF.md git'e yazılır
- heartbeat.py (81) ←4 Kalp atışı: guard.py takılmayı (hang/sonsuz döngü) bununla anlar
- hizli.py (137) ←0 Token tasarrufu: mekanik işi script yapsın, LLM yalnız özeti görsün
- intent.py (617) ←2 LLM tabanli niyet siniflandirici. Kalip yok, ezber yok
- kaggle_apk.py (153) ←1 Ağır APK statik analizini Kaggle'a devret (androguard; telefonda ADB/r
- kaggle_job.py (208) ←2 Kaggle entegrasyonu: ağır işleri (APK analizi, GPU) Kaggle kernel'ine
- lang.py (41) ←0
- learned_router.py (142) ←2 Öğrenme-katmanı-önce yönlendirme: LLM'i olabildiğince AZ kullan
- livesync.py (209) ←1 Canlı git senkronu — ajanın Termux'ta yaptığı HER ŞEY anında claude/co
- local_client.py (98) ←4 Yerel model istemcisi: OpenAI uyumlu /v1/chat/completions (llama.cpp `
- loop.py (1471) ←2
- loop_bugbounty.py (614) ←1 AgentLoop parcasi: Bug bounty kisayolu, oz elestiri ve MethodRunner sa
- loop_evolution.py (880) ←1 AgentLoop parcasi: Kendi kodunu gelistirme (evrim) dongusu
- loop_prompts.py (180) ←3 AgentLoop sistem promptu ve yardimcilari (agent/loop.py'den ayrildi)
- loop_ui.py (118) ←1 AgentLoop parcasi: Arayuz komutlari ve yardimcilar
- memory.py (245) ←4
- method.py (1467) ←3 MethodRunner — uzmanlik metodolojisini adim adim uygulayan genel motor
- obsstore.py (126) ←7 Aranabilir gözlem deposu (claude-mem/PaiCLI esinli): SQLite + FTS5
- openai_client.py (174) ←1 OpenAI-UYUMLU LLM istemcisi — herhangi bir LLM'de çalıştırmak için
- parser.py (306) ←3
- pipguard.py (68) ←2 Eksik modül -> otomatik pip kurulumu için güvenli karar
- planner.py (119) ←1
- plugins.py (52) ←0
- preflight.py (192) ←4 Losmanchos pre-flight self-check
- prompt_engineer.py (77) ←1 Prompt mühendisi katmanı: kullanıcının HAM isteğini LLM'e uygun forma
- purpose.py (25) ←2 Cagri AMACI: task_type cok kaba ('chat' = niyet siniflandirma + sohbet
- quickcheck.py (55) ←1 Hedefli kontrol — LLM analizine göre hızlı ön kontrol
- reflector.py (88) ←1
- replay.py (62) ←1
- report.py (82) ←1 Görev raporu — analiz + komutlar + sonuç
- route_gate.py🔒 (186) ←1 Hakem kapisi: yerel model bir AMAC icin DeepSeek'e yetisti mi? Yetisti
- router.py🔒 (130) ←2
- safety.py (116) ←4
- scanner.py (959) ←2 Losmanchos - Genel guvenlik tarayici
- self_editor.py (210) ←2 Kendi kodunu güvenli şekilde düzenle
- self_model.py (139) ←2 Ajanın kendi kod tabanının haritası. LLM'e enjekte edilir
- self_test.py🔒 (104) ←1 Kod değişikliği sonrası otomatik test
- self_tools.py🔒 (288) ←3 LLM'in kendi kodunu düzenlemek için kullandığı araçlar
- selfknow.py (62) ←1 Ajanın canlı öz-bilgisi: ne olduğunu, hangi modelle çalıştığını, nasıl
- selftrain.py (481) ←1 Otomatik kendi-modelini-eğitme hattı (LLM bağımlılığını azaltma yolu,
- selfupgrade.py (191) ←3 Losmanchos self-upgrade
- session.py (106) ←1
- skillbook.py (279) ←11 Tembel skill sistemi (PaiCLI/superpowers esinli): yetenekler dosya ola
- status.py (124) ←1 Durum panosu: ajanın ne öğrendiği, bulduğu, yaşadığı — tek bakışta
- strategy_memory.py (94) ←6 Strateji ogrenme — basarili stratejileri kaydet, sonraki gorevde kulla
- tasktree.py (75) ←0 Görev ağacı — büyük görevi alt görevlere böl
- templates.py (94) ←1
- timeline.py (62) ←1
- timing.py (152) ←0 LLM tabanli timeout stratejisi
- tools.py (78) ←2
- toolsets.py (167) ←4 Toolset sistemi: adlandırılmış araç grupları (Hermes Agent esinli, sıf
- web_search.py (99) ←1 Internet aramasi — GitHub, Wikipedia, DuckDuckGo
- webterm.py (373) ←0 BİRLEŞİK ARAYÜZ — beyin sayfası (nöron ekranı) + losmanchos.py REPL'i

## scripts
- cloud_train.py (83) ←0 Bulutta (GitHub Actions + Kaggle) eğitim: durum makinesini TEK ADIM il
- kaggle_train_kernel.py (86) ←0 KAGGLE GPU'DA çalışır (telefonda değil). agent/selftrain.py bunu kerne
- live_guard_check.py (52) ←0 Canlı Guard LLM onarım doğrulaması (CI/dev). Geçici repo kopyasında ka
- persist_learning.py (151) ←0 Öğrenme durumunu (oto-skill'ler + gözlem deposu) koşular arası git'te
- train_lora.py (109) ←0 LoRA ince ayar: damitma verisi (tools.distill export) -> kucuk acik mo

## tools
- apk_tools.py⚡ (96) ←0 APK modding araçları
- backup.py⚡ (117) ←2
- beyin_events.py⚡ (45) ←2 Beyin sayfası için hafif olay günlüğü: state/beyin_events.jsonl (yalnı
- beyin_graph.py⚡ (675) ←1 Beyin grafı: bütün repo = nöronlar (modüller), sinapslar (import), ara
- board_graph.py⚡ (122) ←0 Görev grafı: board/events.jsonl + git log -> düğüm/kenar JSON ve tek d
- code_tools.py⚡ (27) ←0 Kod tabaninda hedefli calisma araclari — ajana 'benim gibi dusunmeyi'
- cron_tools.py⚡ (22) ←0 Zamanlanmış görev aracı (agent/cron.py). Ajanın oluşturduğu işler KAPA
- curated_memory_tools.py⚡ (24) ←0 Küratörlü kalıcı bellek aracı (MEMORY.md / USER.md)
- depgraph.py⚡ (70) ←0 Bağımlılık grafiği — dosya değişince ne etkilenir?
- diff.py⚡ (53) ←0
- distill.py🔒⚡ (363) ←7 Damitma verisi: her LLM cagrisini ve gorev sonucunu kaydet (kendi mode
- ext_tools.py⚡ (29) ←0 Edinilen özellik (yatay gen) araçları
- fetch_repo.py⚡ (153) ←0 GitHub deposunu indir, tools/<ad>/ dizinine ekle. LLM ihtiyac duydugun
- file_map_tool.py⚡ (13) ←0 Buyuk dosya haritasi — LLM'e dosyanin yapisal ozetini verir
- file_ref.py⚡ (36) ←0 Dosya referansı — /file komutu için
- github_search.py⚡ (94) ←0 GitHub'da depo ara. Ihtiyac duydugun araci bulmak icin kullan
- kaggle_tools.py⚡ (31) ←0 LOSMANCHOS araçları: ağır işleri Kaggle'a devret (agent/kaggle_job.py
- logs.py⚡ (48) ←0 Log rotation — 1MB üzeri otomatik yedekle
- memory_tools.py⚡ (26) ←0 Aranabilir hafıza araçları (kademeli erişim: önce ara, sonra detay çek
- meter.py⚡ (140) ←1 Token/cagri sayaci: hangi degisiklik ne kadar tasarruf sagladi OLC
- net.py⚡ (73) ←4
- notify.py⚡ (26) ←0
- project.py⚡ (63) ←1 Proje yönetimi — her görev için ayrı klasör
- registry.py⚡ (138) ←7
- sanitize.py⚡ (31) ←2
- session_tools.py⚡ (53) ←0 Geçmiş oturum/gözlem araması (Hermes 'session search' esinli; LLM özet
- setup_yfinance.py⚡ (164) ←0 setup_yfinance.py — yfinance'i Termux'ta saglam sekilde kurar
- show_image.py⚡ (239) ←0 Terminalde görsel arama/gösterme aracı
- skill_tools.py⚡ (46) ←0 Skill araçları: ajan yeteneklerini talep üzerine yükler / yeni yetenek
- stats.py⚡ (71) ←1
- trace.py⚡ (60) ←1 Hata traceback — son N komutu göster
- websearch.py⚡ (43) ←0

## ui
- code_display.py (232) ←7 Kod/renkli gosterim yardimcilari — agent calisirken ne yaptigini goste
- render.py (457) ←5
- split.py (74) ←1 Basit iki bölüm — sohbet ve komut ayrı görünsün
- thinking_display.py (137) ←1 Agent'in 'dusunme' akisini renkli, ayrismis, kaymayan sekilde gosterir

⚡ = dinamik yüklenir (import yok). Toplam: 142 kaynak, 192 test.
