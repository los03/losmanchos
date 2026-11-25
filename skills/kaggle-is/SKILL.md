---
name: kaggle-is
description: Ağır/uzun işleri Kaggle'a devret — GPU, büyük APK analizi, toplu tarama, model eğitimi
tags: kaggle, apk analiz, androguard, manifest, izin, gpu, ağır, uzun, apk, jadx, apktool, toplu, tarama, eğitim, model, llm, ollama, cpu, ram
---
# Kaggle'a iş devri
Telefon yetmediğinde (GPU gerek, çok büyük APK, uzun/ağır toplu iş) Kaggle'ın ücretsiz özel kernel'ini kullan.
- Kimlik kontrol: `python -m agent.kaggle_job ping`
- Çalıştır: `python -m agent.kaggle_job run betik.py [--gpu] [--no-internet] [--slug ad] [--timeout 1800]`
  → çıktı `state/kaggle/<slug>/` altına iner; JSON'daki `stdout` alanı betik çıktısıdır.
- Durum: `python -m agent.kaggle_job status kullanici/slug`
- APK statik analizi (izin, exported bileşen, URL, sır deseni, native lib): `python -m agent.kaggle_apk app.apk` (aracı: `kaggle_apk(yol)`); yerelde denemek için `--local`.
- Veri dosyası göndermek: `run ... --file dosya` → kernel'de `/kaggle/input/<slug>-data/`.
- Python'dan: `from agent.kaggle_job import run_script`; araç: `kaggle_run(code, gpu=False)`.
KURALLAR: Anahtarı (KAGGLE_KEY) asla yazdırma/commit'leme. Betiğe sır gömme. Hafif işi Kaggle'a atma (kuyruk+başlatma ~1-2 dk).
Süre sınırlı (oturum ~9-12 sa, GPU ~30 sa/hafta). Yalnız yetkili olduğun hedefler üzerinde çalış; Kaggle şartlarına uy.
Gerekli paket yoksa: `pip install kaggle six`.
