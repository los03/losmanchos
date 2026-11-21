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
