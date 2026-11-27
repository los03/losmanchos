# Losmanchos

Termux icin otonom DeepSeek ajani.

## Mimari: esas iş git'te, Termux yalnız bağlantı

Gerçek çalışma (test, analiz, canlı LLM doğrulama, APK analizi) **GitHub Actions**
üzerinde (`.github/workflows/`) koşar. Termux'un tek görevi: depoyu güncel tutmak,
dosya (ör. APK) yüklemek ve sonucu `git pull` ile geri çekmek. Komut satırında elle
kod çalıştırmak, token yapıştırmak şart değil.

**Tek seferlik kurulum** (bir daha tekrarlamaya gerek yok):
```
bash scripts/termux_kurulum.sh
```
Token'ı sorar, `~/.git-credentials`'a yazar (chmod 600) ve `git config --global
credential.helper store` ayarlar. Bundan sonra `git pull` / `git push` ve
`scripts/*.sh` komutlarında **token hiç yazılmaz** — git kendi deposundan okur.

**Günlük kullanım (üç komut, hepsi dosya yolu/metin dışında bir şey istemez):**
```
git pull                         # depoyu güncelle, CI sonuçlarını çek
bash scripts/apk_gonder.sh /sdcard/Download/x.apk   # APK'yı CI'a yolla, analiz ettir
bash scripts/tetikle.sh          # testleri/canlı LLM'i CI'da çalıştır (["[kaggle]"] ile APK analizi de)
```
Sonuçlar `reports/` altında commit olarak döner; `git pull` sonrası `cat reports/...`.

## Dizin yapısı
| Yol | Ne işe yarar |
|---|---|
| `agent/`   | Ajanın çekirdeği: `loop.py` orkestratör, `method.py` adım motoru, `client.py` DeepSeek, `kaggle_job.py`/`kaggle_apk.py` Kaggle devri |
| `tools/`   | Ajanın çağırdığı araçlar (dosya, kod, apk, diff, backup...) |
| `skills/`  | Öğrenilmiş/önceden yazılmış görev tarifleri (ör. `kaggle-is`) |
| `ui/`      | Termux TUI render (rich tabanlı) |
| `tests/`   | Her modül için `test_*.py`; `pytest -q` ile çalışır |
| `scripts/` | Termux'tan çağrılan kısa kabuk betikleri: `termux_kurulum.sh` (tek seferlik), `gitlive.sh` (add→commit→pull→push, force yok), `apk_gonder.sh` (APK → `inbox/`), `tetikle.sh` (CI'ı tetikle) |
| `inbox/`   | Termux'tan gönderilen APK'lar; push edilince `apk.yml` otomatik analiz eder |
| `reports/` | CI'ın ürettiği raporlar (APK analizleri, canlı log'lar) — Termux buradan okur |
| `state/`   | **git'e girmez**; token ve çalışma-anı verisi (CI'da secret'tan üretilir) |
| `download/`, `download_denizli/` | Eski/yerel deneme kodları — HANDOFF'ta bilinçli ertelenmiş, dokunulmuyor |
| `.github/workflows/` | `test.yml` (her push testleri), `live.yml` (push ile tetiklenen canlı doğrulama + Kaggle), `apk.yml` (`inbox/` push edilince APK analiz), `run-agent.yml` |

## Ozellikler

- Plan cikarma, yansima, self-critique
- Otomatik yedek, diff takibi, oturum kurtarma
- Modern rich TUI, Markdown render
- Bash executor, kod sandbox, web aramasi
- Kara liste, path denetimi, anonimlestirme
- Bellek: semantik/epizodik/prosedurel
- Model routing (chat/reasoner)

## Kurulum

pkg install -y python git termux-api
git clone https://github.com/los03/losmanchos.git
cd losmanchos
pip install -r requirements.txt

mkdir -p state
echo 'DEEPSEEK_TOKEN' > state/token
chmod 600 state/token

cp /path/to/pow_native .
cp /path/to/librscrypto.so .
chmod +x pow_native

python guard.py

Her kurulumda token: `/sdcard/Download/deepseek_token.txt` dosyasına koy; ilk çalışmada
`state/token`'a kopyalanır. `state/` git'e girmez.

## Çökme koruması (guard.py)

`guard.py` programı alt süreçte çalıştırır. Çökerse: yeniden başlatır -> aynı hata tekrarlanırsa
DeepSeek ile onarım dener (testler geçerse commit) -> olmazsa çöken sürümü `crashed/<zaman>`
branch'ine saklayıp `los-good` etiketindeki son sağlam sürüme döner. Rapor: `state/crash/`.

## Oturumlar arası devir (HANDOFF.md)

İş yarıda kalırsa durum git'te durur. Yeni oturumda: `python -m agent.handoff status`
Komutlar: `start "görev"` · `note "metin"` · `checkpoint "mesaj"` · `done "özet"`

## Token Alma

1. chat.deepseek.com ac, giris yap
2. F12 > Console
3. JSON.parse(localStorage.getItem("userToken")).value
4. Cikani state/token dosyasina yaz

## Komutlar

/exit /new /status /files /memory /undo /paste
/hatirla /model /ozet /stats /sessiz /sablonlar
/gecmis /help

## Lisans

MIT

## Otopilot
- `add`: yeni görev ekler
- `status`: mevcut durumu gösterir
- `loop`: otopilot döngüsünü başlatır
- `stop`: döngüyü durdurur
- log: tail -f ~/ap.log
