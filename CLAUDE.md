# CLAUDE.md — Losmanchos'a hızlı giriş (yeni oturum BURADAN başlasın)

Bu, Termux'ta çalışan **otonom bir LLM ajanıdır**. Mimari: **düşünen LLM** (varsayılan
DeepSeek), **eli-ayağı Termux**. Kullanıcı doğal dilde komut verir; ajan Termux'ta
yapar: bug bounty, dosya/komut, Termux ayarı, ve **kendi kodunu geliştirme (evrim)**.

## İLK İŞ: durumu oku
1. `HANDOFF.md` oku — "Açık oturum" doluysa iş YARIM, oradan devam et.
2. `python -m pytest -q` çalıştır (sandbox'ta `pip install -r requirements.txt` gerekebilir; `httpx` şart).
3. Dal politikası (2026-11-26, KARAR — kullanıcı yetkiyi ajana verdi): TEK aktif çalışma dalı `claude/continue` (main'den türer, main'den geride değil). Kod ajanı main'e doğrudan push ETMEZ; main yalnız claude/continue → main birleşmesiyle ilerler (kullanıcı PR'ı veya `git checkout main && git merge --ff-only origin/claude/continue && git push`). Yeni claude/* dalı AÇILMAZ. Eski dallar ARŞİV: dokunulmaz, silinmez (hiçbiri main'e ancestry ile birleşmiş değil; silmek commit kaybettirir). Force-push/filter-repo yok. İstisna: `scripts/gitlive.sh` (inbox/live-trigger, CI tetik dosyaları) main'e yazmaya devam eder — kod değil.
4. **Dosyaları tek tek okuma — önce grafı sorgula:** `python -m agent.codegraph find <kelime>`,
   `show <dosya>`, `impact <dosya>`; tüm harita `CODEMAP.md`. Sıfırdan anlatım: `docs/NASIL_CALISIR.md`.
   Commit öncesi `python -m agent.codegraph build`. Ölü kod avı: `orphans`.
5. **Token tasarrufu:** `state/`, `CODEMAP.md`, `*.json` önbelleklerine `grep -r`/`cat` ATMA (devasa çıktı);
   dosya yerine graf sorgusu, dosya içinde `file_map`/`read_range` kullan.

## ORTAK PANO + OTOPİLOT (git = sunucu; Termux, Claude, her ajan aynı yerden çalışır)
Direktifler `board/events.jsonl` panosunda (append-only; çakışmaz). Oturum başında HANDOFF'tan ÖNCE:
`python -m agent.autopilot status` → açık/sahiplenilmiş görevler. Çalışmadan önce `claim`, bitince `done <id> "not"`
(olamadıysa `fail`/`release`). Yeni direktif: `python -m agent.autopilot add "görev"`. Başkasının claim'li görevine dokunma
(45 dk sonra düşer). Termux'ta sürekli mod: `python -m agent.autopilot loop` (durdur: `stop`). Otopilot yalnız
`claude/continue`'da çalışır, hakem dosyası değişirse veya test kırmızıysa işi geri alır; saatte en çok 4 iş.

## AJAN OTURUM DİSİPLİNİ (token — zorunlu)
Bu kurallar hem insan hem kod ajanı için: gereksiz tur/çıktı = maliyet.

1. **Tek çalışma ağacı.** Yeniden `git clone` YOK; var olan dizinde `git pull --ff-only`.
2. **Hedefli test.** Değişen modül: `python -m pytest -q tests/test_<ilgili>.py`.
   Full suite yalnız push öncesi **bir kez** (`python -m pytest -q`).
3. **Dar okuma.** Tüm dosya/`sed` ile yüzlerce satır yok. Önce `codegraph find|show|impact`,
   sonra en fazla ~80 satır pencere. Web aramada özet yeterli, uzun sayfa dump yok.
4. **Actions.** Workflow tetikle; ara poll yağmuru yok. Bitince **tek** status/yorum oku.
5. **DeepSeek kotası.** Boş/rate-limit varken batch tetikleme; offline: `selftrain-smoke` / `train-cpu` dry_run.
6. **Tek amaç/tur.** Aynı turda hem büyük keşif hem büyük feature şişirmesi yok.
7. **HANDOFF kısa.** Her oturum sonu 3–8 satır; roman yazma.

## KURALLAR (bozma)
- **Hakem dosyaları** (`CONFIG.judge_files`: guard.py, selfheal.py, agent/handoff.py,
  self_test.py, test_runner.py, evolution_gate.py, self_tools.py) ajan tarafından
  DEĞİŞTİRİLEMEZ; insan/Claude düzenleyebilir ama dikkatle.
- `state/` (token dâhil), `download/`, `apk/` **git'e girmez** (.gitignore). Token'ı
  asla commit'leme/loglama.
- `.bak` üretme — geri alma git ile.
- Her değişikliğe **test yaz** (`tests/test_<modul>.py`). Evrim kapısı sadece bu adı çalıştırır.
- Sandbox'ta denenemeyeni "denenmedi" diye not düş.

## MİMARİ HARİTASI
Giriş: `losmanchos.py` (CLI döngüsü, banner, `/komut`lar) → `agent/loop.py` `AgentLoop.run()`.
`run()` ince orkestratör: `_prepare_turn` → `_dispatch_intent` (özel niyetler; None=TASK'e düş) → `_run_task` (TASK: primer `_run_with_method` method motoru; yetmezse `_legacy_task_loop` durum-makinesi fallback).

**Akış (run içinde):**
`compaction` (12 turda özetle) → `prompt_engineer` (ham isteği netleştir) →
`intent.classify_intent` → dağıtım:
- `RUN_COMMAND` → düz shell komutu, LLM'siz doğrudan `executor.run` (token tasarrufu)
- **ÖĞRENME-KATMANI-ÖNCE** (`learned_router`): TASK gelince önce geçmiş stratejilere bakar; görev %70+ benziyorsa öğrenilen komutları LLM'e HİÇ gitmeden (güvenlik-kapılı) çalıştırır. Vizyon: LLM'i az kullan, öğrenilen katman zamanla yerini alsın.
- `BUG_BOUNTY` → `loop_bugbounty._run_bugbounty_shortcut` → recon + `method.MethodRunner`
- `EVOLUTION` → `loop_evolution._run_evolution` (kendi kodunu düzenle, test+kabul kapısı)
- `UI_COMMAND` / `CHAT` / `TASK` → ilgili yol

**AgentLoop parçaları (mixin):** `loop.py` (çekirdek), `loop_prompts.py` (SYSTEM_BASE),
`loop_bugbounty.py`, `loop_evolution.py`, `loop_ui.py`.

**Çekirdek motor:** `agent/method.py` `MethodRunner` — expertise adımlarını tek tek
uygular, her adım LLM'e sorulur, gözlem→karar. Komutlar `executor`'dan geçer.

**LLM istemcisi:** `agent/client.py` (`DeepSeekClient`, `make_client` fabrikası).
Alternatif: `agent/claude_client.py` (claude CLI) — `CONFIG.provider=auto` claude
kuruluysa onu seçer, yoksa DeepSeek. Telefonda varsayılan DeepSeek.

**Güvenlik:** `agent/safety.py` (yasaklı komutlar) + `executor.classify_risk`
(safe/confirm/block). Tek zemin: hem `executor.run` hem `method._exec_shell` buradan
geçer. `executor.fix_tmp` Termux'ta `/tmp`'yi yazılabilir dizine çevirir.
Çıktı `tools/sanitize.py` ile sırlardan arındırılır.

**Öğrenme/hafıza:**
- `agent/memory.py` — semantic/episodic/procedural/errors. `confidence`+`validated`
  (model notu düşük güven, `add_lesson` doğrulanmış yüksek). `recall(query)` hedefe
  duyarlı + güven ağırlıklı.
- `agent/strategy_memory.py` — işe yarayan komut dizilerini kaydeder, benzer görevde gösterir.
- `agent/compaction.py` — oturum içi özetleme (token + geçmiş kirliliği).
- `agent/diary.py` — oturumlar arası kalıcı günlük (`state/diary.md`), açılışta boot recall.
- `agent/obsstore.py` — SQLite+FTS5 aranabilir gözlem deposu; kademeli erişim (search→get). Araçlar: search_memory/get_memory.
- `agent/skillbook.py` — tembel skill sistemi (`skills/<ad>/SKILL.md`); index prompt'a, eşleşen skill göreve yüklenir. Araçlar: load_skill/save_skill. Görev tam başarılıysa `method._maybe_save_skill` oto-skill yazar (skills/oto-*, kişisel).
- `agent/status.py` — /durum panosu (skill/hafıza/gözlem/strateji/çökme/açık-iş).
- Hata halkası: `executor._known_fix` komut hatasında geçmiş çözümü gösterir; pip auto-install başarılıysa çözümü öğrenir (memory.add_error).

**Evrim güvenliği:** `agent/test_runner.py` `full_test` = syntax→STATIK(tanımsız isim)→
import→test. `agent/acceptance.py` = baştan kabul kriterleri, sonda TÜM test takımı +
hakem dosyası teyidi. `guard.py` = çökme/takılma bekçisi (`agent/heartbeat.py` ile),
hata→yeniden başlat→LLM onarım→`los-good` etiketine rollback.

**Yatay gen (edin):** `agent/feature_transplant.py` `transplant_from_repo` + `/edin <repo>`: izinli-lisanslı repodan aday fonksiyon çıkar → LLM test yazar → karantina (≥2 anlamlı test) → `agent/ext_<ad>.py` olarak terfi. `ext_loader`+`use_ext` ile kullanılır. Komutlar: /durum /evrimgecmis /evrimles /edin /hakkinda.

**Evrim/nesiller:** `agent/evolution_engine.py` = fitness skoru (geçen test + yetenek) + versiyon soyağacı (state/evolution.json). `EvolutionMixin.evolve_generations(n)` = otonom nesil döngüsü (`/evrimles N`): her nesil mutasyon→test→fitness, iyileşirse versiyon↑, test kırılırsa git reset ile geri al, 2 nesil durgunsa dur. Her nesil _run_evolution test kapılı.

**Devir:** `agent/handoff.py` + `HANDOFF.md` — oturumlar arası iş devri.

## TERMUX NOTLARI
- `/tmp` yazılamaz → `executor.fix_tmp` otomatik çevirir; LLM'e de "kullanma" kuralı var.
- Kullanıcı Termux'ta, bilgisayar/ADB yok. Ağ sık kopar → `tools/net.wait_online`.

## BİTİRİRKEN
`HANDOFF.md` güncelle (yapılan/AÇIK/checkpoint/branch), push et. Kullanıcıya: ne değişti
(3-5 satır) + Termux'ta tek blokta `git pull`/test komutları + test edemediklerin.

## Canlı LLM testi: sandbox'tan DEĞİL, GitHub Actions'tan

Claude sandbox'ının ağı DeepSeek'e kapalı (`chat.deepseek.com` / `api.deepseek.com`
çözülmez). Bu bir yetki sorunu değil ağ izin listesi sorunudur; "erişemiyorum" deyip
durma. Gerçek DeepSeek testi `.github/workflows/run-agent.yml` ile yapılır
(`DEEPSEEK_TOKEN` repo secret'ı; `state/token` run içinde yazılıp silinir).
Doğrulandı: 2026-11-24, run 45485564606, exit=0, gerçek DeepSeek yanıtı.

Yöntem (token'ı dosyaya/commit'e/loga yazma, çıktıda maskele):
1. Tetikle: `POST /repos/los03/losmanchos/actions/workflows/run-agent.yml/dispatches`
   gövde `{"ref":"main","inputs":{"task":"<görev>"}}` (başarı kodu 204).
2. Bekle: `GET .../actions/workflows/run-agent.yml/runs?per_page=1&event=workflow_dispatch`
   ile `status=completed` olana dek. Tek komutta 300 sn sınırı var; uzun döngüyü
   KISA çağrılara böl (tek bash çağrısında bekleme döngüsü çıktıyı kaybettirir).
3. Log'u oku: `agent-logs` dalındaki `out.txt`. Dal HER koşuda force-push ile
   yeniden yazılır, bu yüzden `git fetch ... +agent-logs:refs/remotes/origin/agent-logs`
   (başında `+`). `+` olmadan fetch sessizce ESKİ log'u gösterir. Log'un koşuna
   ait olduğunu `git log -1` mesajındaki run id ile doğrula.
4. Basit duman testi görevi: "merhaba, sadece tamam yaz" (workflow varsayılanı).
5. Hazır araç: `GH_TOKEN=... scripts/ci_live.sh dispatch "<görev>"` (run id basar) →
   `status <id>` (kısa, döngüde sor) → `log <id>` (doğru koşunun logunu `+` fetch ile çeker,
   başka koşunun logunuysa uyarır). Her alt komut <30 sn: 300 sn sınırına takılmaz.
   Doğrulandı: `/evrimles 1`, run 45486817390, ~2.5 dk, fitness 8437→8447, v0.1.1, exit=0.
6. **Kalıcılık:** workflow artık değişiklikleri KAYBETMEZ. Koşu `agent-work` dalından devam eder
   (yoksa main'den açar, main'i temiz birleşirse alır), sonunda `git add -A` + `evrim: CI run <id>`
   commit'i, **tam test takımı geçerse** normal push (force YOK, main'e dokunmaz). Testler kalırsa
   push edilmez. `state/` ve `work/` .gitignore'da: token/oturum/hafıza commit'e girmez.
   Doğrulandı: run 45488376383 (agent-work'e commit) → run 45488978777 fitness 8447/822 test'ten
   başladı (önceki koşular hep 8437/821). agent-work'ü main'e almak = PR (kullanıcı kararı).
   Dal belirtmek için `LOS_REF=<dal>` ile dispatch: workflow dosyası o daldaki sürümle çalışır.

