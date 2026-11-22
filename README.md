# Losmanchos

Termux icin otonom DeepSeek ajani.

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

## Mimari (kısa)

- `guard.py` bekçi: çökme + takılma (hang: `agent/heartbeat.py` ile 10 sn sinyal yok) izler, onarır, `los-good`'a döner.
- `agent/loop.py` + `loop_*.py` mixin modülleri: `AgentLoop` buradan oluşur. Bir metot hem `loop.py`'de hem mixin'de tanımlanırsa mixin kopyası ölü koddur; `tests/test_wiring.py` bunu yakalar.
- `agent/learn.py` ders çalışma + eleştirmen kapısı, `agent/toolsmith.py` eksik aracı (pkg → pip → GitHub release) kurar. İkisi de `loop_method.py` içindeki görev akışına bağlı.
- Hakem dosyaları (`CONFIG.judge_files`, `tests/`) agent tarafından değiştirilemez.

## Kendi modeline giden yol (DeepSeek bağımlılığını azaltma)

1. **Veri biriktir:** ajan her LLM çağrısını `state/traces.jsonl`'e yazar (token maskelenir, `LOS_DISTILL=0` kapatır).
   Durum: `python -m tools.distill stats`. Görev başarıyla bitince çağrılar "good", başarısız komutu üreten çağrı "bad".
2. **Dışa aktar:** `python -m tools.distill export sft.jsonl` (tekrarlar ayıklanır, değerlendirme seti ayrı tutulur).
3. **Eğit (Colab/Kaggle GPU):** `python scripts/train_lora.py --data sft.jsonl --out out` → GGUF'a çevir (dosya başındaki yönerge).
4. **Telefonda sun:** `pkg install llama-cpp`, `sh scripts/local_model.sh start ~/models/los.gguf`.
5. **Hakem kapısı:** `python -m agent.route_gate eval --apply` yerel modeli ayrılmış eval setinde DeepSeek ile kıyaslar,
   yetenen amaçları (`intent`, `plan_steps`, `command`) `state/routing.json`'a yerel olarak yazar; düşerse geri alır.
   Yerel hata/boş cevapta çağrı otomatik DeepSeek'e düşer. Rota dosyası yoksa her şey DeepSeek'tedir.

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
