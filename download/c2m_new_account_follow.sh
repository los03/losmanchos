#!/data/data/com.termux/files/usr/bin/bash
# Yeni hesap oluştur + kpekegtmen'i takip et

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TARGET="${1:-kpekegtmen}"
ACCOUNTS_FILE="$HOME/c2m_accounts.txt"

# Çalışan proxy
PROXY="176.111.37.5:39811"

touch "$ACCOUNTS_FILE"

gen_o() { python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))"; }

calc_checksum() {
    python3 -c "
import sys
s = '|'.join(sys.argv[1:]) + '|'
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$@"
}

# Hesap bilgileri
TS=$(date +%s)
U="user${TS}"
E="test${TS}@test.com"
D=$(python3 -c "import secrets; print(secrets.token_hex(8))")
PW="asddsa03"

O=$(gen_o)
CK=$(calc_checksum "$D" "$E" "$O" "$PW" "$U")
EMAIL_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$E")

echo "=== Hesap: $U ==="
echo ""

# 1. Register (proxy ile)
echo "=== Register (proxy: $PROXY) ==="
REG=$(curl -s --max-time 10 -x "http://$PROXY" -X POST "https://api.c2me.cc/b/register?password=$PW&device_id=$D&checksum=$CK&email=$EMAIL_ENC&username=$U&o=$O" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

echo "Register: $REG"
echo ""

if ! echo "$REG" | grep -q '"status": "OK"'; then
    echo "❌ Register başarısız"
    exit 1
fi

echo "✅ Register OK"
echo ""

# 2. Hesap aktif mi?
sleep 2
echo "=== Hesap kontrolü ==="
O2=$(gen_o)
CK2=$(calc_checksum "$U" "$O2" "$PW")
ME=$(curl -s --max-time 10 -x "http://$PROXY" "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$U&password=$PW&o=$O2&checksum=$CK2" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

echo "ME: $(echo "$ME" | head -c 100)"
echo ""

if echo "$ME" | grep -q "err_authentication"; then
    echo "❌ Hesap aktif değil"
    exit 1
fi

echo "✅ Hesap aktif"
echo ""

# 3. Follow
echo "=== Follow: $TARGET ==="
O3=$(gen_o)
CK3=$(calc_checksum "$TARGET" "$U" "$O3" "$PW")
FOLLOW=$(curl -s --max-time 10 -x "http://$PROXY" "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$U&password=$PW&o=$O3&checksum=$CK3" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

echo "Follow: $FOLLOW"
echo ""

if echo "$FOLLOW" | grep -q '"status": "OK"'; then
    echo "🎉 BAŞARILI!"
    echo "$U|$PW" >> "$ACCOUNTS_FILE"
    echo ""
    echo "Hesap: $U"
    echo "Şifre: $PW"
    echo "Takip: $TARGET"
elif echo "$FOLLOW" | grep -q "err_already_following"; then
    echo "⚠️  Zaten takip ediyor"
    echo "$U|$PW" >> "$ACCOUNTS_FILE"
else
    echo "❌ Follow başarısız"
    echo "Hesap oluştu: $U / $PW"
    echo "$U|$PW" >> "$ACCOUNTS_FILE"
fi
