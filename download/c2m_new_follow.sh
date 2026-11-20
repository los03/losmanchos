#!/data/data/com.termux/files/usr/bin/bash
# Yeni hesap oluştur + takip et

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TARGET="${1:-kpekegtmen}"

gen_o() { python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))"; }

# ─── Hesap oluştur ───
TS=$(date +%s)
U="user${TS}"
E="test${TS}@test.com"
D=$(python3 -c "import secrets; print(secrets.token_hex(8))")
PW="asddsa03"
O=$(gen_o)

CK=$(python3 -c "
import sys
d, e, o, p, u = sys.argv[1:6]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = d + '|' + e + '|' + o + '|' + p + '|' + u + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$D" "$E" "$O" "$PW" "$U")

EMAIL_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$E")

echo "=== Hesap oluşturuluyor ==="
echo "Username: $U"
echo "Email: $E"
echo ""

REG=$(curl -s --http2 -X POST "https://api.c2me.cc/b/register?password=$PW&device_id=$D&checksum=$CK&email=$EMAIL_ENC&username=$U&o=$O" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed)

echo "Register: $REG"
echo ""

if ! echo "$REG" | grep -q '"status": "OK"'; then
    echo "❌ Register başarısız"
    exit 1
fi

# ─── Follow ───
sleep 2

O2=$(gen_o)
CK2=$(python3 -c "
import sys
t, u, o, p = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = t + '|' + u + '|' + o + '|' + p + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$TARGET" "$U" "$O2" "$PW")

echo "=== Takip ediliyor: $TARGET ==="
FOLLOW=$(curl -s --http2 "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$U&password=$PW&o=$O2&checksum=$CK2" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed)

echo "Follow: $FOLLOW"
echo ""

if echo "$FOLLOW" | grep -q '"status": "OK"'; then
    echo "✅ Başarılı!"
    echo ""
    echo "Hesap: $U"
    echo "Şifre: $PW"
elif echo "$FOLLOW" | grep -q "err_already_following"; then
    echo "⚠️  Zaten takip ediyor"
    echo ""
    echo "Hesap: $U"
    echo "Şifre: $PW"
else
    echo "❌ Follow başarısız: $FOLLOW"
fi
