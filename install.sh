#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"

echo "🔧 LOSMANCHOS kuruluyor..."
pkg update -y >/dev/null 2>&1 || true
pkg install -y python git termux-api >/dev/null 2>&1 || true

pip install --upgrade pip >/dev/null 2>&1 || true
pip install -r requirements.txt

mkdir -p state/backup state/logs

if [ ! -f state/token ]; then
  if [ -f /sdcard/Download/deepseek_token.txt ]; then
    cp /sdcard/Download/deepseek_token.txt state/token
    chmod 600 state/token
    echo "✅ Token kopyalandı: state/token"
  else
    echo ""
    echo "⚠  Token bulunamadı."
    echo "   Manuel: echo 'TOKEN' > state/token && chmod 600 state/token"
  fi
fi

echo ""
echo "✅ Kurulum tamam. Çalıştır: python guard.py   (çökerse otomatik kurtarır)"
