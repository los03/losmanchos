#!/data/data/com.termux/files/usr/bin/bash

TARGET="${1:-unlucbh}"
STORY_ID="${2:-334154081}"
LIKE_COUNT="${3:-20}"
SLEEP_SEC="${4:-5}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TOR_PROXY="127.0.0.1:9050"
TOR_CTRL="127.0.0.1:9051"

# Tor kontrol portu açık mı?
if ! nc -z 127.0.0.1 9051 2>/dev/null; then
    echo "⚠️  Tor kontrol portu (9051) kapalı. Açılıyor..."
    echo "ControlPort 9051" >> $PREFIX/etc/tor/torrc
    echo "CookieAuthentication 0" >> $PREFIX/etc/tor/torrc
    pkill tor
    sleep 2
    tor &
    sleep 15
fi

echo "🎯 Hedef: $TARGET / story $STORY_ID"
echo "📊 Like sayısı: $LIKE_COUNT"
echo ""

TOTAL=0
FAILED=0

for i in $(seq 1 "$LIKE_COUNT"); do
    # Her like'tan önce yeni Tor kimliği
    echo -e 'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT' | nc 127.0.0.1 9051 > /dev/null 2>&1
    sleep 3
    
    # Yeni IP kontrolü
    TOR_IP=$(curl -s --max-time 10 --socks5 $TOR_PROXY https://check.torproject.org/api/ip 2>/dev/null | grep -o '"IP":"[^"]*"' | cut -d'"' -f4)
    
    PW=$(python3 -c "import secrets; print(secrets.token_hex(20))")
    NICK="anon-$(python3 -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:15])" "$PW")"
    O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")
    CK=$(python3 -c "
import sys
nick, o, pw, sid = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = nick + '|' + o + '|' + pw + '|' + sid + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$NICK" "$O" "$PW" "$STORY_ID")
    
    RESP=$(curl -s --http2 --socks5 "$TOR_PROXY" --max-time 60 \
        -X POST \
        "https://api.c2me.cc/b/like_story?story_id=$STORY_ID&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
        -w "\nHTTP:%{http_code}" 2>/dev/null)
    
    CODE=$(echo "$RESP" | tail -1 | cut -d: -f2)
    BODY=$(echo "$RESP" | head -n -1)
    
    if echo "$BODY" | grep -q '"status": "OK"'; then
        TOTAL=$((TOTAL + 1))
        echo "[$i/$LIKE_COUNT] ✅ $TOR_IP"
    elif echo "$BODY" | grep -q "err_ip_limit_reached"; then
        FAILED=$((FAILED + 1))
        echo "[$i/$LIKE_COUNT] ⚠️  IP limiti (IP: $TOR_IP)"
    else
        FAILED=$((FAILED + 1))
        echo "[$i/$LIKE_COUNT] ❌ $BODY (IP: $TOR_IP)"
    fi
    
    sleep "$SLEEP_SEC"
done

echo ""
echo "📊 Başarılı: $TOTAL / $LIKE_COUNT"
