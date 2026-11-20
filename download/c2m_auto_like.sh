#!/data/data/com.termux/files/usr/bin/bash

TARGET="${1:-}"
LIKE_COUNT="${2:-5}"

if [ -z "$TARGET" ]; then
    echo "Kullanım: $0 <hedef_nick> [like_sayisi]"
    echo "Örnek: $0 Kedyloji 5"
    exit 1
fi

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TOR_PROXY="127.0.0.1:9050"

gen_anon() {
    PW=$(python3 -c "import secrets; print(secrets.token_hex(20))")
    NICK="anon-$(python3 -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:15])" "$PW")"
    echo "$NICK|$PW"
}

like_story() {
    local story_id="$1"
    local use_tor="$2"
    IFS='|' read -r NICK PW <<< "$(gen_anon)"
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
" "$NICK" "$O" "$PW" "$story_id")
    local proxy_opt=""
    [ "$use_tor" = "tor" ] && proxy_opt="--socks5 $TOR_PROXY"
    curl -s --http2 $proxy_opt --max-time 30 \
        "https://api.c2me.cc/b/like_story?story_id=$story_id&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
        -w "\nHTTP:%{http_code}" 2>/dev/null
}

echo "🔍 $TARGET kullanıcısının story'leri çekiliyor..."

# Hedefin profilini çek (Tor'suz)
PROFILE=$(~/c2m_all.sh bio 48328 asddsa03 "$TARGET" 2>/dev/null)

# Story ID'lerini çıkar
STORY_IDS=$(echo "$PROFILE" | grep -o '"story_id":[0-9]*' | cut -d: -f2 | sort -u)

if [ -z "$STORY_IDS" ]; then
    echo "❌ $TARGET kullanıcısının story'si yok veya kullanıcı bulunamadı."
    echo ""
    echo "💡 Story'si olan birini deneyin:"
    echo "   ~/c2m_all.sh shuffle 48328 asddsa03 | grep -o '\"nick\": \"[^\"]*\"' | head -10"
    exit 1
fi

STORY_COUNT=$(echo "$STORY_IDS" | wc -l)
echo "📸 $STORY_COUNT story bulundu:"
for id in $STORY_IDS; do echo "   - $id"; done
echo ""

CURRENT=0
TOTAL=0
IP_LIMIT_HIT=0

echo "❤️  Like'lar gönderiliyor (hedef: $LIKE_COUNT)..."
echo ""

for story_id in $STORY_IDS; do
    if [ "$TOTAL" -ge "$LIKE_COUNT" ]; then break; fi
    CURRENT=$((CURRENT + 1))
    
    if [ "$CURRENT" -le 3 ]; then
        USE_TOR=""
        echo "  [$CURRENT] Story $story_id → normal"
    else
        USE_TOR="tor"
        echo "  [$CURRENT] Story $story_id → Tor"
    fi
    
    RESP=$(like_story "$story_id" "$USE_TOR")
    BODY=$(echo "$RESP" | head -n -1)
    
    if echo "$BODY" | grep -q "err_ip_limit_reached"; then
        echo "     ⚠️  IP limiti! Tor'a geçiliyor..."
        IP_LIMIT_HIT=1
        RESP=$(like_story "$story_id" "tor")
        BODY=$(echo "$RESP" | head -n -1)
    fi
    
    if echo "$BODY" | grep -q '"status": "OK"'; then
        echo "     ✅ Başarılı"
        TOTAL=$((TOTAL + 1))
    else
        echo "     ❌ $BODY"
    fi
    sleep 2
done

echo ""
echo "═══════════════════════════════"
echo "📊 Özet:"
echo "   Hedef: $TARGET"
echo "   Toplam story: $STORY_COUNT"
echo "   Başarılı like: $TOTAL"
echo "   IP limiti: $([ "$IP_LIMIT_HIT" = "1" ] && echo "Evet (Tor)" || echo "Hayır")"
echo "═══════════════════════════════"
