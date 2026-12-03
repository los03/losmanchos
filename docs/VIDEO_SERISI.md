# YouTube serisi (@mindenginecore)

10 dikey video (<=58 sn). Başlık/açıklama/etiketler `tools/senaryolar.json` içinde (`baslik`, `aciklama`, `etiketler`).

## Üretim (Termux)
```bash
cd ~/losmanchos && git pull
bash scripts/video.sh seri 56 0.6      # 10 video sırayla (her biri ~5-10 dk), mp4 + .txt (başlık/açıklama) Download/video/ klasörüne iner
bash scripts/video.sh tarayici-arama 56 0.6   # tek video
bash scripts/video.sh liste
```
Token: `GH_TOKEN` env veya `state/gh_token`, yoksa sorar. Videoları Actions render eder (short.yml, çıktı `short-<ad>.mp4`, dal `short-out`; her koşu öncekini ezer, bu yüzden betik her videoyu hemen indirir).

## Liste
1. `tarayici-arama`: I told my AI to open a browser and search by itself #Shorts
2. `tarayici-form`: My AI filled a web form without any help #Shorts
3. `resim-bul`: My AI found a picture and drew it in the terminal #Shorts
4. `yazi-yaz`: I asked my AI to write an article and save it as a file #Shorts
5. `gorev-zamanla`: My AI runs a task every morning while I sleep #Shorts
6. `renk-degistir`: I told my AI to change its own color #Shorts
7. `telefon-kontrol`: My AI turned on my phone's flashlight and vibration #Shorts
8. `kamera-anlat`: My AI took a photo with my phone and described it #Shorts
9. `ekran-oku`: My AI reads my screen and explains it #Shorts
10. `yeni-beceri`: My AI taught itself a new skill #Shorts

## Notlar
- Videolar, ajanın gerçek modüllerinden kurulan DEMO akışının animasyonudur (canlı kayıt değil); açıklama satırı bunu belirtir.
- `arac` adımları gerçek araç fonksiyonlarını gösterir (5. alan `tool:<ad>`).
- Yeni senaryo: `tools/senaryolar.json`'a ekle, `python -m tools.beyin_demo --list` ile gör; pytest `tests/test_beyin_yerlesim.py` biçimi ve araç adlarını doğrular.
- Hız `hiz` (0.3-1), bitiş videonun bitişinden 9 sn önce.


## Seri 3 (20 yeni video, dikkat ceken kancalar once)
`bash scripts/video.sh seri3 56 0.6` — liste onceliklidir (ilk 5: 5-gorev-60sn, buzdolabi-yemek, sifre-guc, ekran-hata-coz, fener-mors). Her videonun `next` alani bir sonrakine baglanir. Veriler ornek/demodur (aciklamada belirtilir).

## Seri 4 (19 video: oyun, kisa film, AI resim, LLM nasil calisir)
`bash scripts/video.sh seri4 56 0.6` — ilk video `gorsel-nasil` (gurultuden resme 3 asama). Oyunlar: yilan-oyunu, sayi-tahmin, xox-yenilmez, tas-kagit-makas, oyun-fikri. Film: kisa-film, storyboard. Egitici: llm-nasil-yazar, token-nedir, halusinasyon, ogrenme-nasil, prompt-fark. Veriler/sayilar ornektir (videoda belirtilir).

## Seri 2 (10 yeni video: tablo / grafik / harita / kod sonuclu)
`bash scripts/video.sh seri2 175 0.6` — her video bitisinde Like/Follow/bildirim karti + 'Next:' satiri. Sablonlar: AI vs hata (3 deneme), ayni gorev iki yontem, 60 sn beyin ici.

- **ai-vs-hata** — AI vs Bug: it gets 3 tries to fix a failing test #Shorts
- **iki-yontem** — Same task, two methods: which one is faster for an AI? #Shorts
- **beyin-60sn** — 60 seconds inside an AI's brain: which parts work hardest? #Shorts
- **sifre-uret** — I asked an AI to write a password generator. Watch it think #Shorts
- **hava-durumu** — AI checks the weather in 4 cities at once #Shorts
- **konum-bul** — AI finds cafes near you using your phone's location #Shorts
- **cevir** — AI translates a sentence and saves it to a file #Shorts
- **dosya-duzenle** — AI renames 200 messy files in seconds #Shorts
- **hesap-makinesi** — I asked an AI to build a calculator. Watch the code appear #Shorts
- **fatura-ozet** — AI turns a messy bill list into one clear chart #Shorts

## YouTube'a oto-yukleme (tools/youtube_upload.py)
Baslik/aciklama/etiket zaten `senaryolar.json`'dan gelir; `video.sh` indirdigi her mp4'u `.txt`'siyle yukler.
1. Google Cloud: YouTube Data API v3 ac, OAuth istemcisi olustur (tur: **TV ve sinirli girisli cihazlar**), `state/yt_client.json` = `{"client_id":"...","client_secret":"..."}`. Onay ekranini "Production"a al (Testing'de refresh token 7 gunde olur).
2. Tek sefer: `python -m tools.youtube_upload auth` (Client ID/secret sorar, yapistir; sonra telefonda kodu gir). yt_client.json elle yazmak gerekmez.
3. Sonra `bash scripts/video.sh seri2 175 0.6` her videoyu indirir + yukler. Kapat: `LOS_YT=0`. Gizlilik: `LOS_YT_PRIVACY=public|unlisted|private` (vars. private).
4. Kota: ~6 video/gun. Dolunca durur; ertesi gun `python -m tools.youtube_upload bekleyen`.
Not: dogrulanmamis API projesinde yuklenen videolar audit'e kadar private kilitli kalabilir. Gercek yuklemede DENENMEDI (sandbox'ta Google hesabi yok).
