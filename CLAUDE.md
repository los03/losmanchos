# CLAUDE.md — Losmanchos'a hızlı giriş (yeni oturum BURADAN başlasın)

Bu, Termux'ta çalışan **otonom bir LLM ajanıdır**. Mimari: **düşünen LLM** (varsayılan
DeepSeek), **eli-ayağı Termux**. Kullanıcı doğal dilde komut verir; ajan Termux'ta
yapar: bug bounty, dosya/komut, Termux ayarı, ve **kendi kodunu geliştirme (evrim)**.

## İLK İŞ: durumu oku
1. `HANDOFF.md` oku — "Açık oturum" doluysa iş YARIM, oradan devam et.
2. `python -m pytest -q` çalıştır (sandbox'ta `pip install -r requirements.txt` gerekebilir; `httpx` şart).
3. Geliştirme: `main`'den görev başına `claude/<görev>` dalı aç (eski `claude/losmanchos-setup-quss03` main'e birleşti ve silindi). `main`'e doğrudan push YOK; PR ile. Telefon açılışta kendi mevcut dalını `--ff-only` günceller: `main` dışı bir dalda kalmışsa main'i görmez (`git branch --show-current` ile bak).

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
