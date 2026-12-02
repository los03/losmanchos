# HANDOFF — oturumlar arası devir

## Açık oturum
<!-- OPEN:BEGIN -->
- [2026-12-02] [x] SADELESTIRME (kullanici: gereksiz dosyalardan kurtul): egitim hatti kaldirildi (agent/selftrain.py, scripts/cloud_train|kaggle_train_kernel|train_lora, train-cloud/train-cpu/selftrain-smoke workflow, ilgili 3 test). Kaggle arac/APK yolu (kaggle_job/kaggle_apk, apk.yml, live.yml) DURUYOR. Repo gecmisi temizlendi (tek commit); eski PR refs GitHub'da kalir. pytest 2061 yesil.
- [2026-12-02] [~] BEYIN MESAJ-HIKAYESI v2 (TikTok canli yayin): beyin_events.stage() (t, out turu) + loop.py 5 kanca -> beyin_template.html hikaye karti (6 adim cubugu, neden, adim sureleri, cikti daktilo animasyonu: metin/kod/dosya/ses/video simgesi), 📊 boyut=kullanim modu (stage olaylari _usage'a sayilir), 🎥 kamera aktif nöronu takip. Onizleme YALNIZ LOS_BEYIN_SHOW=1. GitHub taramasi (DeepTrace/AeroGraph/vapviz/bizbrain) eksikleri: SIRADA: GUVENLI GOSTERI MODU (canlida izleyici mesaji arac/shell calistirmasin), zaman-yolculugu kaydirici (replay scrub), token halkasi + tok/sn + maliyet, animasyon presetleri (Sakin/Aktif/Firtina/Kalp), TikTok yorum koprusu (TikTokLive py, resmi API degil), dikey 9:16. Gercek tarayicida/DeepSeek ile DENENMEDI (yalniz smoke + demo).
- [2026-12-02] [x] BEYIN v3 (gerçek sayfa, video DEĞİL): düğüm aralığı geniş (SP 1.7, itme 2600), aktif nöron parlak / diğerleri sönük (dimK: act/glow/say'e göre), sıcak kenar daha kalın+parıltılı; 📈 token/hız çipi (tok: çağrı·↑↓ kr·kr/sn, LangRay/Agentis esinli); zaman tüneline kaydırıcı (scrub = tek olayı yeniden oynat, ▶ kaydırıcıdan itibaren); demo'ya hata→düzeltme yolculuğu. pytest beyin 60 yeşil; gerçek tarayıcıda DENENMEDI. SIRADA: dikey 9:16, güvenli gösteri modu, sunum presetleri, TikTok yorum köprüsü. NOT: test_toolsets `inject` aracı kümesiz (önceden kırık).
- [2026-12-02] [x] BEYIN v4: bloom parıltı + belirgin beyin hattı; 📄 KOD PENCERESİ (beynin altında): stage kancaları (agent/loop.py `_stage(` satırı ±) ve araç fonksiyonları sunucuda GERÇEK kaynaktan kesilip sayfaya gömülür (beyin_graph.code_index, ~55 KB, cap 140 KB); stageShow/toolEv/emit olayında pencere o parçaya geçer (yalnız gösterir, çalıştırmaz/yazmaz). SIRADA: arac sahnesi için demoda araç eşlemesi, sakin/aktif/fırtına preseti, 9:16. Tarayıcıda DENENMEDI.
- [2026-12-02] [x] BEYIN v6: 🎚 hiz presetleri (Sakin/Aktif/Firtina, parcacik hizi PS) + 📱 dikey 9:16 modu (canvas ortada, paneller hizali). pytest beyin 67 + smoke yesil; gercek tarayicida DENENMEDI. SIRADA: guvenli gosteri modu, TikTok yorum koprusu.
- [2026-12-02] [x] YAYIN HAZIRLIGI (YAPILDI yerelde; push bekliyor) (kullanici istegi): 2B beyin (BRAIN3D kapali), demo girdisi 'merhaba' (mesaj->nöronlar->cikti), kod penceresi dikey 9:16'da KAPANMAYACAK sekilde olcule, YouTube Shorts icin tools/render_short.mjs. Push token GECERSIZ cikti (kullanici yeni token verecek); yerel commit + /mnt/user-data/outputs/*.patch yedek. Yeni oturum: `git am` veya yerel degisiklikleri tekrar uygula, sonra tools/beyin_demo.py ile reports/beyin-demo.html uret.
<!-- OPEN:END -->

## Yeni oturum icin (token bitmesine karsi)
1. `git am beyin-v6.patch` (veya HANDOFF'taki degisiklikleri uygula), gecerli token ile `git push origin claude/continue`.
2. Actions > **Short** > Run workflow: dikey mp4 + demo html artifact'i uretir (chromium burada yok, dogrulanmadi).
3. Kontrol: 9:16'da kod penceresi (altta) ve hikaye karti (ustte) beyni kapatmiyor mu? fit() portrede ust 190px + alt %27 ayirir; gerekirse bu sayilari ayarla.
4. 2B: BRAIN3D=false varsayilan. Demo ilk yolculuk: 'merhaba'.

## Kod penceresi v2 (yazma efekti)
- codeShow: karakter karakter yazar (~1.5 sn, 70-520 kr/sn), imlec ▌ yanip soner, yazarken en alta kayar, bitince vurgulu satira yumusak kayar. Tarayicida DENENMEDI.
- SIRADA (arastirmadan): syntax renklendirme (once tokenla, sonra kes: codemotion ilkesi), mac tarzi pencere cubugu, 'novice type' hatali yazip silme (hata->duzeltme demosu icin), pause/stop/replay (vapviz), run gecmisi + JSON disa aktar (LangRay), token yukari/asagi (LangRay), tema secenekleri.

## Jarvis HUD / Shorts v3
- SHORT modu (?short veya `python -m tools.beyin_demo --short` -> reports/beyin-short.html, SHORT hep acik): beyin cizimi yerine Jarvis HUD (halkalar, donen yaylar, tarama), ajanlar ust sirada, kod penceresi sabit yukseklikte altta, yavas tempo (adim 4.8 sn, yazma ~3.4 sn), kamera takibi KAPALI (sagâ€‘sola kayma yok), demoda gercek commit/gorev yazilari gizli, arka planda kullanici adi filigrani (?ad=@noron.os).
- Kullanici adi onerisi: @noron.os (alternatif: @jarvis.beyin, @beyin.exe). Tarayicida/Actions karelerinde dogrulama bekliyor.
- v3.1 Actions karesiyle DOGRULANDI: ajanlar kartin altinda ust sirada, filigran gorunur, kod kutusu sabit. Kalan: ajan etiketleri birbirine yakin (aralik 300 -> 340 dene), filigran dugumlerin arkasinda soluk. Kontrol HTML'i: reports/beyin-short.html (python -m tools.beyin_demo --short).
