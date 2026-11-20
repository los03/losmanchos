#!/data/data/com.termux/files/usr/bin/bash
# Tor üzerinden hesap oluştur + takip et

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TARGET="${1:-kpekegtmen}"
MAX="${2:-10}"
ACCOUNTS_FILE="$HOME/c2m_accounts.txt"

TOR_SOCKS="127.0.0.1:9052"
TOR_CTRL="127.0.0.1:9053"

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

tor_ready() {
    curl -s --max-time 5 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null | grep -qE "^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$"
}

tor_ip() {
    curl -s --max-time 15 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null
}

tor_newnym() {
    echo -e 'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT' | nc 127.0.0.1 9053 > /dev/null 2>&1
    sleep 15
}

# Tor kontrol
if ! tor_ready; then
    echo "⚠️  Tor çalışmıyor, başlatılıyor..."
    pkill -9 -f tor 2>/dev/null
    sleep 3
    tor --SocksPort 9052 --ControlPort 9053 --CookieAuthentication 0 --DataDirectory ~/.tor_data &
    sleep 25
fi

if ! tor_ready; then
    echo "❌ Tor başlatılamadı"
    exit 1
fi

echo "✅ Tor aktif (IP: $(tor_ip))"
echo "🎯 Hedef: $TARGET"
echo "🔄 Max deneme: $MAX"
echo ""

SUCCESS=0
FAILED=0

for i in $(seq 1 "$MAX"); do
    echo "=== Deneme $i/$MAX ==="

    # Her denemede yeni Tor IP
    if [ "$i" -gt 1 ]; then
        tor_newnym
    fi
    CURRENT_IP=$(tor_ip)
    echo "   Tor IP: $CURRENT_IP"

    # Hesap
    TS=$(date +%s)
    U="user${TS}"
    E="test${TS}@test.com"
    D=$(python3 -c "import secrets; print(secrets.token_hex(8))")
    PW="asddsa03"

    O=$(gen_o)
    CK=$(calc_checksum "$D" "$E" "$O" "$PW" "$U")
    EMAIL_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$E")

    # Register (Tor ile)
    REG=$(curl -s --max-time 15 --socks5 "$TOR_SOCKS" -X POST "https://api.c2me.cc/b/register?password=$PW&device_id=$D&checksum=$CK&email=$EMAIL_ENC&username=$U&o=$O" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    echo "   Register: $REG"

    if ! echo "$REG" | grep -q '"status": "OK"'; then
        FAILED=$((FAILED + 1))
        echo "   ❌ Başarısız"
        echo ""
        continue
    fi

    # Aktif mi?
    sleep 2
    O2=$(gen_o)
    CK2=$(calc_checksum "$U" "$O2" "$PW")
    ME=$(curl -s --max-time 10 --socks5 "$TOR_SOCKS" "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$U&password=$PW&o=$O2&checksum=$CK2" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if echo "$ME" | grep -q "err_authentication"; then
        FAILED=$((FAILED + 1))
        echo "   ⚠️  Hesap pasif"
        echo ""
        continue
    fi

    echo "   ✅ Hesap aktif"

    # Follow
    O3=$(gen_o)
    CK3=$(calc_checksum "$TARGET" "$U" "$O3" "$PW")
    FOLLOW=$(curl -s --max-time 10 --socks5 "$TOR_SOCKS" "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$U&password=$PW&o=$O3&checksum=$CK3" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if echo "$FOLLOW" | grep -q '"status": "OK"'; then
        SUCCESS=$((SUCCESS + 1))
        echo "$U|$PW" >> "$ACCOUNTS_FILE"
        echo "   ✅ Follow OK"
        echo ""
        echo "🎉 BAŞARILI!"
        echo "Hesap: $U"
        echo "Şifre: $PW"
        echo "Proxy: Tor ($CURRENT_IP)"
        echo ""
    elif echo "$FOLLOW" | grep -q "err_already_following"; then
        SUCCESS=$((SUCCESS + 1))
        echo "$U|$PW" >> "$ACCOUNTS_FILE"
        echo "   ⚠️  Zaten takip ediyor"
        echo ""
    else
        FAILED=$((FAILED + 1))
        echo "   ❌ Follow: $FOLLOW"
        echo ""
    fi

    sleep 3
done

echo ""
echo "════════════════════════════════════════════════════"
echo "📊 SONUÇ"
echo "════════════════════════════════════════════════════"
echo "   ✅ Başarılı:  $SUCCESS"
echo "   ❌ Başarısız: $FAILED"
echo "   📈 Toplam:    $MAX"
echo "════════════════════════════════════════════════════"
