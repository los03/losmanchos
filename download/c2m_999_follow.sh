#!/data/data/com.termux/files/usr/bin/bash
# 999 hesap dene + kpekegtmen'i takip et

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TARGET="${1:-kpekegtmen}"
MAX="${2:-999}"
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
PROXIES=(
    "190.71.72.85:2525"
    "176.111.37.5:39811"
    "38.210.201.144:999"
    "193.192.37.121:8080"
    "103.125.160.178:83"
    "202.73.27.116:1080"
    "122.3.87.41:8080"
    "89.43.133.131:8080"
    "185.196.182.29:8080"
    "147.161.246.246:11368"
    "147.161.246.246:10805"
    "147.161.246.246:10767"
    "147.161.246.246:10757"
    "147.161.246.246:10924"
    "147.161.246.246:11336"
    "147.161.246.246:12278"
    "147.161.246.246:10557"
    "147.161.246.246:10308"
    "147.161.246.246:12156"
    "147.161.246.246:10572"
)

PROXY_COUNT=${#PROXIES[@]}

echo "=== 999 HESAP DENEMESİ ==="
echo "Hedef: $TARGET"
echo "Max: $MAX"
echo "Proxy: $PROXY_COUNT"
echo ""

SUCCESS=0
FAILED=0
PROXY_IDX=0

for i in $(seq 1 "$MAX"); do
    # Proxy seç (döngüsel)
    PROXY_IDX=$(( (i - 1) % PROXY_COUNT ))
    PROXY="${PROXIES[$PROXY_IDX]}"

    # Her 10 denemede bir özet
    if [ $((i % 10)) -eq 0 ]; then
        echo ""
        echo "=== [ $i / $MAX ] ✅ $SUCCESS ❌ $FAILED ==="
        echo ""
    fi

    # Hesap
    TS=$(date +%s%N | cut -c1-13)
    U="user${TS}"
    E="test${TS}@test.com"
    D=$(python3 -c "import secrets; print(secrets.token_hex(8))")
    PW="asddsa03"

    O=$(gen_o)
    CK=$(calc_checksum "$D" "$E" "$O" "$PW" "$U")
    EMAIL_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$E")

    # Register
    REG=$(curl -s --max-time 10 -x "http://$PROXY" -X POST "https://api.c2me.cc/b/register?password=$PW&device_id=$D&checksum=$CK&email=$EMAIL_ENC&username=$U&o=$O" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if ! echo "$REG" | grep -q '"status": "OK"'; then
        FAILED=$((FAILED + 1))
        echo -n "."
        continue
    fi

    # Aktif mi?
    sleep 1
    O2=$(gen_o)
    CK2=$(calc_checksum "$U" "$O2" "$PW")
    ME=$(curl -s --max-time 8 -x "http://$PROXY" "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$U&password=$PW&o=$O2&checksum=$CK2" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if echo "$ME" | grep -q "err_authentication"; then
        FAILED=$((FAILED + 1))
        echo -n "x"
        continue
    fi

    # Follow
    O3=$(gen_o)
    CK3=$(calc_checksum "$TARGET" "$U" "$O3" "$PW")
    FOLLOW=$(curl -s --max-time 8 -x "http://$PROXY" "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$U&password=$PW&o=$O3&checksum=$CK3" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if echo "$FOLLOW" | grep -q '"status": "OK"'; then
        SUCCESS=$((SUCCESS + 1))
        echo "$U|$PW" >> "$ACCOUNTS_FILE"
        echo "$U|$PW|$TARGET|$PROXY" >> "$SUCCESS_FILE"
        echo ""
        echo "✅ [ $i ] $U (Proxy: $PROXY)"
    elif echo "$FOLLOW" | grep -q "err_already_following"; then
        SUCCESS=$((SUCCESS + 1))
        echo "$U|$PW" >> "$ACCOUNTS_FILE"
        echo "$U|$PW|$TARGET|$PROXY" >> "$SUCCESS_FILE"
        echo ""
        echo "⚠️  [ $i ] $U (zaten takip)"
    else
        FAILED=$((FAILED + 1))
        echo -n "f"
    fi

    sleep 2
done

echo ""
echo ""
echo "════════════════════════════════════════════════════"
echo "📊 SONUÇ"
echo "════════════════════════════════════════════════════"
echo "   ✅ Başarılı:  $SUCCESS"
echo "   ❌ Başarısız: $FAILED"
echo "   📈 Toplam:    $MAX"
echo "════════════════════════════════════════════════════"
