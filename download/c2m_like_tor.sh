#!/data/data/com.termux/files/usr/bin/bash
# C2ME Story Liker v6.0 - TOR FINAL
# IP limitini aşmak için Tor + NEWNYM kullanır

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; M='\033[0;35m'
C='\033[0;36m'; W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; BOLD='\033[1m'

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
ACC_NICK="darkgothnox"
ACC_PW="asddsa03"
TOR_SOCKS="127.0.0.1:9050"
TOR_CTRL="127.0.0.1:9051"

line() { printf "${D}%s${N}\n" "────────────────────────────────────────────────────"; }
dline() { printf "${D}%s${N}\n" "════════════════════════════════════════════════════"; }

banner() {
    clear
    printf "${M}${BOLD}"
    echo "  ╔══════════════════════════════════════════════╗"
    echo "  ║          STORY LIKER  v6.0 (TOR)             ║"
    echo "  ║          Hesap: $ACC_NICK              ║"
    echo "  ╚══════════════════════════════════════════════╝"
    printf "${N}\n"
}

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

gen_anon() {
    local pw=$(python3 -c "import secrets; print(secrets.token_hex(20))")
    local nick="anon-$(python3 -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:15])" "$pw")"
    echo "$nick|$pw"
}

# ─── Tor Fonksiyonları ───
tor_ready() {
    curl -s --max-time 5 --socks5 "$TOR_SOCKS" https://check.torproject.org/api/ip 2>/dev/null | grep -q '"IsTor":true'
}

tor_ip() {
    curl -s --max-time 15 --socks5 "$TOR_SOCKS" https://check.torproject.org/api/ip 2>/dev/null | grep -o '"IP":"[^"]*"' | cut -d'"' -f4
}

tor_newnym() {
    echo -e 'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT' | nc 127.0.0.1 9051 > /dev/null 2>&1
    sleep 10
}

# ─── Story Çekme (anon) ───
fetch_stories() {
    local target="$1"
    local anon=$(gen_anon)
    local a_nick=$(echo "$anon" | cut -d'|' -f1)
    local a_pw=$(echo "$anon" | cut -d'|' -f2)
    
    # get_user_info
    local o=$(gen_o)
    local ck=$(calc_checksum "$a_nick" "$o" "$a_pw" "$target")
    local result=$(curl -s --max-time 15 \
        "https://api.c2me.cc/b/get_user_info?user=$target&nick=$a_nick&password=$a_pw&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null | \
    python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    for s in data.get('stories', []):
        print(f\"{s.get('story_id')}|{s.get('type','?')}|{s.get('like_count',0)}\")
except: pass
" 2>/dev/null)
    [ -n "$result" ] && { echo "$result"; return 0; }
    
    # get_bio_with_idle
    o=$(gen_o)
    ck=$(calc_checksum "$a_nick" "$o" "$a_pw")
    result=$(curl -s --max-time 15 \
        "https://api.c2me.cc/b/get_bio_with_idle?enabled_check=1&u=$target&nick=$a_nick&password=$a_pw&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null | \
    python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    for s in data.get('stories', []):
        print(f\"{s.get('story_id')}|{s.get('type','?')}|{s.get('like_count',0)}\")
except: pass
" 2>/dev/null)
    [ -n "$result" ] && { echo "$result"; return 0; }
    
    return 1
}

# ─── Like At ───
send_like() {
    local story_id="$1"
    local use_tor="$2"
    IFS='|' read -r nick pw <<< "$(gen_anon)"
    local o=$(gen_o)
    local ck=$(calc_checksum "$nick" "$o" "$pw" "$story_id")
    local proxy=""
    [ "$use_tor" = "1" ] && proxy="--socks5 $TOR_SOCKS"
    curl -s --http2 $proxy --max-time 60 -X POST \
        "https://api.c2me.cc/b/like_story?story_id=$story_id&nick=$nick&password=$pw&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
        -w "\nHTTP:%{http_code}" 2>/dev/null
}

# ─── ANA PROGRAM ───
banner

printf "${C}🔍 Tor kontrol ediliyor...${N}\n"
if tor_ready; then
    TOR_IP=$(tor_ip)
    printf "${G}✅ Tor aktif${N} ${D}(IP: $TOR_IP)${N}\n"
    TOR_AVAILABLE=1
else
    printf "${Y}⚠️  Tor kapalı. Başlatılıyor...${N}\n"
    tor &
    sleep 20
    if tor_ready; then
        printf "${G}✅ Tor başladı${N}\n"
        TOR_AVAILABLE=1
    else
        printf "${R}❌ Tor başlatılamadı${N}\n"
        TOR_AVAILABLE=0
    fi
fi

# NEWNYM kontrolü
if nc -z 127.0.0.1 9051 2>/dev/null; then
    printf "${G}✅ Kontrol portu (9051) açık${N}\n"
    NEWNYM_OK=1
else
    printf "${Y}⚠️  Kontrol portu (9051) kapalı — NEWNYM çalışmayabilir${N}\n"
    NEWNYM_OK=0
fi
line
echo ""

while true; do
    printf "${W}${BOLD}👤 Kullanıcı adı girin ${N}${D}(veya 'q' çıkış)${N}: "
    read -r TARGET
    [ "$TARGET" = "q" ] && break
    [ -z "$TARGET" ] && { printf "${R}❌ Boş!${N}\n"; continue; }
    
    printf "\n${C}🔍 ${BOLD}$TARGET${N}${C} aranıyor...${N}\n"
    STORIES=$(fetch_stories "$TARGET")
    
    if [ -z "$STORIES" ]; then
        printf "${R}❌ $TARGET için story bulunamadı!${N}\n\n"
        continue
    fi
    
    STORY_COUNT=$(echo "$STORIES" | wc -l)
    printf "${G}✅ ${BOLD}$STORY_COUNT${N}${G} story bulundu!${N}\n\n"
    
    printf "${W}${BOLD}📸 Story Listesi:${N}\n"
    line
    printf "${D}%-5s %-20s %-15s %-10s${N}\n" "#" "STORY ID" "TIP" "LIKE"
    line
    IDX=0
    while IFS='|' read -r sid stype slike; do
        IDX=$((IDX + 1))
        [ "$stype" = "v" ] && TI="🎬 Video" || TI="📷 Fotoğraf"
        printf "${C}%-5s${N} %-20s ${M}%-15s${N} ${Y}%-10s${N}\n" "$IDX" "$sid" "$TI" "$slike"
    done <<< "$STORIES"
    line
    echo ""
    
    printf "${W}${BOLD}❤️  Kaç like? ${N}${D}(varsayılan: $STORY_COUNT)${N}: "
    read -r LIKE_COUNT
    [ -z "$LIKE_COUNT" ] && LIKE_COUNT=$STORY_COUNT
    
    USE_TOR=0
    if [ "$TOR_AVAILABLE" = "1" ]; then
        printf "${W}${BOLD}🧅 Tor kullanılsın mı? ${N}${D}(e/h, varsayılan: e)${N}: "
        read -r TOR_ANSWER
        [ "$TOR_ANSWER" != "h" ] && USE_TOR=1
    fi
    
    printf "${W}${BOLD}⏳ Bekleme ${N}${D}(saniye, varsayılan: 3)${N}: "
    read -r SLEEP_SEC
    [ -z "$SLEEP_SEC" ] && SLEEP_SEC=3
    
    echo ""
    dline
    printf "${W}${BOLD}🚀 Başlıyor...${N}\n"
    printf "${D}   Hedef: $TARGET | Story: $STORY_COUNT | Like: $LIKE_COUNT${N}\n"
    printf "${D}   Tor: $([ "$USE_TOR" = "1" ] && echo "Evet" || echo "Hayır") | NEWNYM: $([ "$NEWNYM_OK" = "1" ] && echo "Evet" || echo "Hayır")${N}\n"
    dline
    echo ""
    
    TOTAL=0; FAILED=0; IP_LIMIT=0
    STORY_ARRAY=($(echo "$STORIES" | cut -d'|' -f1))
    STORY_COUNT=${#STORY_ARRAY[@]}
    
    for i in $(seq 1 "$LIKE_COUNT"); do
        STORY_IDX=$(( (i - 1) % STORY_COUNT ))
        STORY_ID=${STORY_ARRAY[$STORY_IDX]}
        
        # Her 5 like'ta bir NEWNYM
        if [ "$USE_TOR" = "1" ] && [ "$NEWNYM_OK" = "1" ] && [ $((i % 5)) -eq 1 ] && [ "$i" -gt 1 ]; then
            printf "${D}  🔄 Yeni Tor IP alınıyor...${N}\n"
            tor_newnym
            printf "${D}     Yeni IP: $(tor_ip)${N}\n"
        fi
        
        RESP=$(send_like "$STORY_ID" "$USE_TOR")
        CODE=$(echo "$RESP" | tail -1 | cut -d: -f2)
        BODY=$(echo "$RESP" | head -n -1)
        
        if echo "$BODY" | grep -q '"status": "OK"'; then
            TOTAL=$((TOTAL + 1))
            printf "${G}  [%2d/%2d] ✅ Story %s${N}\n" "$i" "$LIKE_COUNT" "$STORY_ID"
        elif echo "$BODY" | grep -q "err_ip_limit_reached"; then
            IP_LIMIT=$((IP_LIMIT + 1))
            printf "${Y}  [%2d/%2d] ⚠️  IP limiti${N}\n" "$i" "$LIKE_COUNT"
            
            # Tor ile tekrar dene
            if [ "$USE_TOR" = "1" ] && [ "$NEWNYM_OK" = "1" ]; then
                printf "${D}     🔄 Tor IP yenileniyor...${N}\n"
                tor_newnym
                printf "${D}     Yeni IP: $(tor_ip)${N}\n"
                RESP=$(send_like "$STORY_ID" "1")
                BODY=$(echo "$RESP" | head -n -1)
                if echo "$BODY" | grep -q '"status": "OK"'; then
                    TOTAL=$((TOTAL + 1))
                    IP_LIMIT=$((IP_LIMIT - 1))
                    printf "${G}     ✅ Tor ile başarılı${N}\n"
                fi
            fi
        else
            FAILED=$((FAILED + 1))
            printf "${R}  [%2d/%2d] ❌ HTTP $CODE${N}\n" "$i" "$LIKE_COUNT"
        fi
        sleep "$SLEEP_SEC"
    done
    
    echo ""
    dline
    printf "${W}${BOLD}📊 SONUÇ${N}\n"
    dline
    printf "${G}   ✅ Başarılı:  $TOTAL${N}\n"
    printf "${Y}   ⚠️  IP limiti: $IP_LIMIT${N}\n"
    printf "${R}   ❌ Başarısız: $FAILED${N}\n"
    dline
    echo ""
    
    printf "${W}${BOLD}🔄 Başka kullanıcı? ${N}${D}(e/h)${N}: "
    read -r CONTINUE
    [ "$CONTINUE" = "h" ] && break
    banner
done

printf "\n${M}${BOLD}👋 Görüşürüz!${N}\n\n"
