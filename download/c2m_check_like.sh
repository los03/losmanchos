#!/data/data/com.termux/files/usr/bin/bash

TARGET="${1:-unlucbh}"
STORY_ID="${2:-334154081}"
LIKE_COUNT="${3:-10}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

# get_bio_with_idle ile like_count çek
get_like_count() {
    local target="$1"
    local story_id="$2"
    local o=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")
    local ck=$(python3 -c "
import sys
nick, o, pw = sys.argv[1:4]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = nick + '|' + o + '|' + pw + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "48328" "$o" "asddsa03")
    
    curl -s "https://api.c2me.cc/b/get_bio_with_idle?enabled_check=1&u=$target&nick=48328&password=asddsa03&o=$o&checksum=$ck" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed | \
    python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    for s in data.get('stories', []):
        if str(s.get('story_id')) == '$story_id':
            print(s.get('like_count', '?'))
            sys.exit(0)
    print('?')
except Exception as e:
    print('?')
" 2>/dev/null
}

# Like at
like_story() {
    local story_id="$1"
    local pw=$(python3 -c "import secrets; print(secrets.token_hex(20))")
    local nick="anon-$(python3 -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:15])" "$pw")"
    local o=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")
    local ck=$(python3 -c "
import sys
nick, o, pw, sid = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = nick + '|' + o + '|' + pw + '|' + sid + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$nick" "$o" "$pw" "$story_id")
    
    curl -s --http2 --max-time 30 \
        "https://api.c2me.cc/b/like_story?story_id=$story_id&nick=$nick&password=$pw&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
        -w "\nHTTP:%{http_code}" 2>/dev/null
}

echo "🔍 $TARGET / story $STORY_ID"
echo ""

BEFORE=$(get_like_count "$TARGET" "$STORY_ID")
echo "📊 Önce: like_count = $BEFORE"
echo ""

TOTAL=0
for i in $(seq 1 "$LIKE_COUNT"); do
    RESP=$(like_story "$STORY_ID")
    BODY=$(echo "$RESP" | head -n -1)
    
    if echo "$BODY" | grep -q '"status": "OK"'; then
        TOTAL=$((TOTAL + 1))
        echo "  [$i/$LIKE_COUNT] ✅"
    else
        echo "  [$i/$LIKE_COUNT] ❌ $BODY"
    fi
    sleep 2
done

echo ""
sleep 3
AFTER=$(get_like_count "$TARGET" "$STORY_ID")
echo "📊 Sonra: like_count = $AFTER"
echo ""

if [ "$BEFORE" != "?" ] && [ "$AFTER" != "?" ]; then
    DIFF=$((AFTER - BEFORE))
    echo "📈 Fark: +$DIFF"
    echo "📊 Başarılı like: $TOTAL"
    if [ "$DIFF" -gt 0 ]; then
        echo "✅ Like'lar sayıldı!"
    else
        echo "⚠️  Like'lar sayılmadı (C2ME anon like'ları saymıyor olabilir)"
    fi
else
    echo "📊 Başarılı like: $TOTAL"
    echo "⚠️  Like_count alınamadı (story get_bio'da görünmüyor)"
fi
