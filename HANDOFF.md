# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Tek main + kod grafı devam; büyük metot refaktörü + client sağlamlığı
**Dal:** `claude/continue` (TEK aktif; main yalnız birleşmeyle ilerler; force-push/filter-repo/dal silme YOK)
**Başladı / güncel:** 2026-11-26 · Kaggle dataset bekleme süresi büyütüldü (28MB/40 dosya wheelhouse için 600s yetmiyordu)
**Durum:** YARIM (küçük kuyruk) — pytest 1547 geçti / 1 skip; canlı DeepSeek ÇALIŞIYOR (Actions); live-guard canlı geçti
**Sonraki ajan girişi:** clone + checkout claude/continue; pip install; pytest yeşil tut; canlı işler Actions'ta (live.yml / live-guard.yml; sandbox DeepSeek'e erişemez); `live` dispatch (kaggle=true) ile Kaggle APK fix'ini doğrula, commit yorumundaki **kapk** bloğuna bak

**Bu turda:**
- Kaggle APK dataset bekleme kuyruğu çözüldü: c80518f/9f62b8e'de `--page-size 200` fix'ine rağmen "dataset hazır olmadı" sürüyordu çünkü androguard wheelhouse ~28MB/40 dosya ve Kaggle'ın yeni sürümü işleyip tüm dosyaları listelemesi 600s'yi aşabiliyor → `_upload_dataset` varsayılan `wait` 600→1200s, `poll` 10→15s; `run_script`'e `ds_wait` parametresi eklendi (kaggle_apk gibi çağıranlar ayarlayabilir); `live.yml`'de "Kaggle APK analizi" adımının `timeout-minutes` 25→40 (dataset bekleme + kernel çalışma toplamı artık sığıyor); regresyon: `tests/test_kaggle_job.py::test_upload_dataset_default_wait_covers_large_wheelhouse`, `::test_run_script_forwards_ds_wait`
- **Doğrulanmadı:** bu fix henüz canlıda (Actions `live` dispatch, kaggle=true) koşmadı — sandbox'tan Kaggle API'ye erişim yok. Sonraki ajan dispatch edip commit yorumundaki **kapk** çıktısını kontrol etmeli; hâlâ "hazır olmadı" hatası gelirse wait'i daha da büyütmek veya wheelhouse'u state/ içinde run'lar arası cache'lemek (her seferinde yeniden indirmemek) bir sonraki adım olmalı

**AÇIK (öncelik):**
1. Kaggle APK (3b) — dataset bekleme fix'i canlıda doğrulanmadı (yukarıya bak): `live` dispatch (kaggle=true) sonucunu commit yorumundan oku; hâlâ hata varsa wait'i artır / wheelhouse cache'le
2. Büyük metotlar (karakterizasyon testi önce): loop_bugbounty._iterative_improve 180, method.run 170, losmanchos.main 166, method._exec_http 156, handle_command 154, loop_evolution._run_evolution 146, client._complete_raw 144
3. Hakem dosyaları: değiştirilmedi
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)
