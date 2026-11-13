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

python losmanchos.py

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
