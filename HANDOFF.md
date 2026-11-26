# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Tek main + kod grafı devam; büyük metot refaktörü + client sağlamlığı
**Dal:** `claude/continue` (TEK aktif; main yalnız birleşmeyle ilerler; force-push/filter-repo/dal silme YOK)
**Başladı / güncel:** 2026-11-26 · canlı doğrulama + executor.run bölündü
**Durum:** YARIM (küçük kuyruk) — pytest 1545 geçti / 1 skip; canlı DeepSeek ÇALIŞIYOR (Actions); live-guard canlı geçti
**Sonraki ajan girişi:** clone + checkout claude/continue; pip install; pytest yeşil tut; canlı işler Actions'ta (live.yml / live-guard.yml; sandbox DeepSeek'e erişemez)

**Bu turda:**
- DeepSeek token yenilendi (repo secret DEEPSEEK_TOKEN) → canlı LLM geçti
- `live-guard.yml` + `scripts/live_guard_check.py`: guard.repair gerçek LLM ile uçtan uca geçti
- `live.yml`: main'e doğrudan push adımı kaldırıldı; dispatch edilen dalı checkout eder; `kaggle` girdisi
- `kaggle_job._upload_dataset`: eski sürüm "ready" yarışı kapatıldı (yüklenen tüm dosyalar `datasets files --page-size 200` ile beklenir)
- `executor.run` 199→39 satır (18 dal kilidi: tests/test_executor_run_branches.py)

**AÇIK (öncelik):**
1. Kaggle APK (3b) — dataset düzeltmesi sonrası canlı doğrulama bitmedi: `live` dispatch (kaggle=true) sonucunu commit yorumundan oku; çıktı offline wheel ile androguard kuruyor mu (kernel internetsiz: pypi çözülmüyor)
2. Büyük metotlar (karakterizasyon testi önce): loop_bugbounty._iterative_improve 180, method.run 170, losmanchos.main 166, method._exec_http 156, handle_command 154, loop_evolution._run_evolution 146, client._complete_raw 144
3. Hakem dosyaları: değiştirilmedi
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)
