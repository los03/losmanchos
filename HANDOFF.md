# HANDOFF — oturumlar arası devir

## Açık oturum
<!-- OPEN:BEGIN -->
- [2026-12-02] [x] SADELESTIRME (kullanici: gereksiz dosyalardan kurtul): egitim hatti kaldirildi (agent/selftrain.py, scripts/cloud_train|kaggle_train_kernel|train_lora, train-cloud/train-cpu/selftrain-smoke workflow, ilgili 3 test). Kaggle arac/APK yolu (kaggle_job/kaggle_apk, apk.yml, live.yml) DURUYOR. Repo gecmisi temizlendi (tek commit); eski PR refs GitHub'da kalir. pytest 2061 yesil.
- [2026-12-02] [~] BEYIN MESAJ-HIKAYESI (TikTok canli yayin icin): tools/beyin_events.stage() + agent/loop.py'de 5 kanca (mesaj/niyet/yonlendirici/llm/cevap; arac mevcut 'tool' olayindan) -> beyin_template.html ust 'hikaye karti' (6 adim cubugu, neden, isik yolu). Mesaj/cevap onizlemesi YALNIZ LOS_BEYIN_SHOW=1. Testler: tests/test_beyin_stage.py + smoke 6 adim. SIRADA: kullanim-boyutu modu (az kullanilan kuculsun), cikti paneli (kod/dosya/ses/video), dikey 9:16 gorunum, GUVENLI GOSTERI MODU (canlida izleyici mesaji arac/shell calistirmasin). Gercek tarayicida/DeepSeek ile DENENMEDI.
<!-- OPEN:END -->
