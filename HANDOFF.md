# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Dal temizliği + Kaggle entegrasyonu devamı
**Başladı:** 2026-11-25 04:55 · branch `main` · commit `5402638`
**Durum:** YARIM
**Notlar:**
- [04:55] Kaggle selftrain hattı main'e taşındı (agent/selftrain.py, scripts/kaggle_train_kernel.py, route_gate.readiness); gerçek Kaggle hesabı+GPU ile DENENMEDİ, sahte CLI ile test edildi
- [04:55] AÇIK: fixes-on-main dalındaki method.py iyileştirmeleri (yönelim-komutu/veri-okuma sinyali ayrımı, doğrulayıcı dürüstlüğü) main'e elle taşınmalı — dal çok eski, kör merge 'veri uydurma yasağı' kuralını SİLER
- [04:55] AÇIK: train-pipeline/stream-and-e2e/trace-collect/guard-monotonic main'den 170+ commit geride, muhtemelen ölü/süpürülmüş hatlar — silinsin mi karar gerek
- [04:55] AÇIK (KULLANICI KARARI): route_gate.py/distill.py/router.py CONFIG.judge_files'a eklensin mi? (eklenirse evrilen ajan bunları değiştiremez)
**Son değişiklikler:**
(henüz yok)
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)
