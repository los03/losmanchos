# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Durum:** main yeşil (pytest 1036 geçti). Tek kırmızı `test_gitlive::test_gate_green_lands` = SANDBOX artefaktı (test `code.py` stdlib modülünü gölgeliyor → pdb import patlar); CI'da geçer, regresyon DEĞİL.

**Bu oturum (2026-11-26):** `_legacy_task_loop` kurulum fazı `_legacy_build_plan`'a çıkarıldı (546→~464 satır; seam=`(state, project, _task_target)`; davranış birebir, sadece taşıma). Test: `tests/test_loop_split.py::test_legacy_build_plan_cikarildi`. CODEMAP yeniden kuruldu.

**CANLI KOŞU DOĞRULANDI (2026-11-26, sha 0d88db1):** `live.yml` push-tetikli. CI'da pytest **1040 geçti / 0 kırmızı** → sandbox'taki `test_gitlive` artefaktı CI'da YOK, refactor temiz doğrulandı; offline 15/15; caps yeşil; **canlı DeepSeek gerçek yanıt** verdi ("Merhaba!…"); kaggle ping ok. Git-okunur özet: `reports/live-last.md` (token'sız). Tekrar koşmak için `.github/live-trigger` bump + push.

**AÇIK (sıra):**
1. Self-train verisi KOTA-tıkalı: agent-work'te ~36/200 'good', çağrıların ~%93'ü boş. 'good'≥200 → `train-cpu dry_run=false`. (Kota saatine göre tetikleme kullanıcı isteğiyle ertelendi — boş tetikleme yok.)
2. route_gate bulut değerlendirmesi: eğitilmiş `los.gguf` bekliyor (1 bitmeden başlayamaz).
3. `loop.py` daha bölünebilir: while döngüsü (~460 satır) hâlâ büyük; stall/progress + hallucination-guard blokları aday ama stateful + canlı DeepSeek sandbox'ta yok → riskli, tek temiz çıkarımda durduruldu.
4. KULLANICI KARARI: eski `claude/*` dalları silinsin mi.

**Kural:** her adım önce `git pull --ff-only`, pytest yeşil olmadan push YOK. Canlı DeepSeek sandbox'ta DENENEMEZ (DNS kapalı) → Actions.
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)
