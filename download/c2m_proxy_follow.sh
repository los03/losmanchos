#!/data/data/com.termux/files/usr/bin/bash
# Farklı proxy'lerle hesap oluştur + follow

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TARGET="${1:-kpekegtmen}"
ACCOUNTS_FILE="$HOME/c2m_accounts.txt"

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

# Çalışan proxy'ler (proxy_check.py'den)
PROXIES=(
    "190.71.72.85:2525"
    "38.210.201.144:999"
    "193.192.37.121:8080"
    "103.125.160.178:83"
    "202.73.27.116:1080"
    "122.3.87.41:8080"
    "89.43.133.131:8080"
    "185.196.182.29:8080"
)

echo "=== $TARGET için hesap oluşturuluyor ==="
echo ""

for proxy in "${PROXIES[@]}"; do
    echo "=== Proxy: $proxy ==="

    # Hesap
    TS=$(date +%s)
    U="user${TS}"
    E="test${TS}@test.com"
    D=$(python3 -c "import secrets; print(secrets.token_hex(8))")
    PW="asddsa03"

    O=$(gen_o)
    CK=$(calc_checksum "$D" "$E" "$O" "$PW" "$U")
    EMAIL_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$E")

    # Register
    REG=$(curl -s --max-time 10 -x "http://$proxy" -X POST "https://api.c2me.cc/b/register?password=$PW&device_id=$D&checksum=$CK&email=$EMAIL_ENC&username=$U&o=$O" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if ! echo "$REG" | grep -q '"status": "OK"'; then
        echo "  ❌ Register: $REG"
        echo ""
        continue
    fi

    echo "  ✅ Register OK: $U"

    # Aktif mi?
    sleep 2
    O2=$(gen_o)
    CK2=$(calc_checksum "$U" "$O2" "$PW")
    ME=$(curl -s --max-time 10 -x "http://$proxy" "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$U&password=$PW&o=$O2&checksum=$CK2" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if echo "$ME" | grep -q "err_authentication"; then
        echo "  ⚠️  Hesap pasif"
        echo ""
        continue
    fi

    echo "  ✅ Aktif"

    # Follow
    O3=$(gen_o)
    CK3=$(calc_checksum "$TARGET" "$U" "$O3" "$PW")
    FOLLOW=$(curl -s --max-time 10 -x "http://$proxy" "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$U&password=$PW&o=$O3&checksum=$CK3" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null)

    if echo "$FOLLOW" | grep -q '"status": "OK"'; then
        echo "  ✅ Follow OK"
        echo "$U|$PW" >> "$ACCOUNTS_FILE"
        echo ""
        echo "🎉 BAŞARILI!"
        echo "Hesap: $U"
        echo "Şifre: $PW"
        echo "Proxy: $proxy"
        exit 0
    else
        echo "  ❌ Follow: $FOLLOW"
    fi
    echo ""
done

echo "❌ Hiçbir proxy başarılı olmadı"
exit 1
