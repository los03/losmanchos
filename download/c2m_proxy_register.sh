#!/data/data/com.termux/files/usr/bin/bash
# Proxy ile hesap oluştur + follow (farklı proxy'ler)

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TARGET="${1:-kpekegtmen}"
ACCOUNTS_FILE="$HOME/c2m_accounts.txt"
SUCCESS_FILE="$HOME/c2m_success.txt"

touch "$ACCOUNTS_FILE" "$SUCCESS_FILE"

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

# Proxy listesi
echo "=== Proxy listesi toplanıyor ==="
PROXIES=$( (
    curl -s --max-time 5 "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=5000&country=all&ssl=all&anonymity=all" 2>/dev/null
    curl -s --max-time 5 "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt" 2>/dev/null
    curl -s --max-time 5 "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt" 2>/dev/null
) | sort -u | head -50 )

PROXY_COUNT=$(echo "$PROXIES" | wc -l)
echo "Proxy sayısı: $PROXY_COUNT"
echo ""

# Çalışan proxy'leri bul
echo "=== Çalışan proxy'ler aranıyor ==="
WORKING_PROXIES=""
CHECKED=0
for proxy in $PROXIES; do
    CHECKED=$((CHECKED + 1))
    [ $((CHECKED % 10)) -eq 0 ] && echo -n "."

    IP=$(curl -s --max-time 3 -x "http://$proxy" https://api.ipify.org 2>/dev/null)
    if [ -n "$IP" ]; then
        WORKING_PROXIES="$WORKING_PROXIES $proxy"
        echo ""
        echo "✅ $proxy (IP: $IP)"
    fi
done
echo ""

WORKING_ARRAY=($WORKING_PROXIES)
WORKING_COUNT=${#WORKING_ARRAY[@]}

echo "Çalışan proxy: $WORKING_COUNT"
echo ""

if [ "$WORKING_COUNT" -lt 2 ]; then
    echo "❌ En az 2 çalışan proxy gerekli"
    exit 1
fi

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

# 1. Register (proxy 1)
REG_PROXY="${WORKING_ARRAY[0]}"
echo "=== Register (proxy: $REG_PROXY) ==="

REG=$(curl -s --max-time 10 -x "http://$REG_PROXY" -X POST "https://api.c2me.cc/b/register?password=$PW&device_id=$D&checksum=$CK&email=$EMAIL_ENC&username=$U&o=$O" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

echo "Register: $REG"
echo ""

if ! echo "$REG" | grep -q '"status": "OK"'; then
    echo "❌ Register başarısız"
    exit 1
fi

echo "✅ Register OK"
echo ""

# 2. Hesap aktif mi? (proxy 2)
sleep 2
CHECK_PROXY="${WORKING_ARRAY[1]}"
echo "=== Hesap kontrolü (proxy: $CHECK_PROXY) ==="

O2=$(gen_o)
CK2=$(calc_checksum "$U" "$O2" "$PW")
ME=$(curl -s --max-time 10 -x "http://$CHECK_PROXY" "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$U&password=$PW&o=$O2&checksum=$CK2" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

echo "ME: $(echo "$ME" | head -c 100)"
echo ""

if echo "$ME" | grep -q "err_authentication"; then
    echo "❌ Hesap aktif değil"
    exit 1
fi

echo "✅ Hesap aktif"
echo ""

# 3. Follow (proxy 3 veya proxy 1)
if [ "$WORKING_COUNT" -ge 3 ]; then
    FOLLOW_PROXY="${WORKING_ARRAY[2]}"
else
    FOLLOW_PROXY="${WORKING_ARRAY[0]}"
fi
echo "=== Follow (proxy: $FOLLOW_PROXY) ==="

O3=$(gen_o)
CK3=$(calc_checksum "$TARGET" "$U" "$O3" "$PW")
FOLLOW=$(curl -s --max-time 10 -x "http://$FOLLOW_PROXY" "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$U&password=$PW&o=$O3&checksum=$CK3" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

echo "Follow: $FOLLOW"
echo ""

if echo "$FOLLOW" | grep -q '"status": "OK"'; then
    echo "🎉 BAŞARILI!"
    echo "$U|$PW" >> "$ACCOUNTS_FILE"
    echo "$U|$PW|$TARGET|$REG_PROXY" >> "$SUCCESS_FILE"
    echo ""
    echo "Hesap: $U"
    echo "Şifre: $PW"
    echo "Register proxy: $REG_PROXY"
    echo "Follow proxy: $FOLLOW_PROXY"
elif echo "$FOLLOW" | grep -q "err_already_following"; then
    echo "⚠️  Zaten takip ediyor"
    echo "$U|$PW" >> "$ACCOUNTS_FILE"
    echo "$U|$PW|$TARGET|$REG_PROXY" >> "$SUCCESS_FILE"
else
    echo "❌ Follow başarısız"
    echo "Hesap oluştu: $U / $PW"
    echo "$U|$PW" >> "$ACCOUNTS_FILE"
fi
