#!/data/data/com.termux/files/usr/bin/bash
# C2ME Follow + Like v1.1
# IP değişimi SADECE limit uyarısı alınca yapılır

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; M='\033[0;35m'
C='\033[0;36m'; W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; BOLD='\033[1m'

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TOR_SOCKS="127.0.0.1:9052"
TOR_CTRL="127.0.0.1:9053"

line() { printf "${D}%s${N}\n" "────────────────────────────────────────────────────"; }
dline() { printf "${D}%s${N}\n" "════════════════════════════════════════════════════"; }

banner() {
    clear
    printf "${M}${BOLD}"
    echo "  ╔══════════════════════════════════════════════╗"
    echo "  ║       FOLLOW + LIKE  v1.1                    ║"
    echo "  ║       IP değişimi: sadece limit uyarısında   ║"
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

tor_ready() {
    curl -s --max-time 10 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null | grep -qE "^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$"
}

tor_ip() {
    curl -s --max-time 20 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null
}

tor_newnym() {
    echo -e 'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT' | nc 127.0.0.1 9053 > /dev/null 2>&1
    sleep 10
}

send_follow() {
    local target="$1"
    local use_tor="$2"
    IFS='|' read -r nick pw <<< "$(gen_anon)"
    local o=$(gen_o)
    local ck=$(calc_checksum "$nick" "$o" "$pw" "$target")
    local proxy=""
    [ "$use_tor" = "1" ] && proxy="--socks5 $TOR_SOCKS"
    curl -s --http2 $proxy --max-time 60 -X GET \
        "https://api.c2me.cc/b/follow?follow_nick=$target&nick=$nick&password=$pw&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
        -w "\nHTTP:%{http_code}" 2>/dev/null
}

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

fetch_stories() {
    local target="$1"
    local anon=$(gen_anon)
    local a_nick=$(echo "$anon" | cut -d'|' -f1)
    local a_pw=$(echo "$anon" | cut -d'|' -f2)
    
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

# ─── ANA PROGRAM ───
banner

if tor_ready; then
    TOR_IP=$(tor_ip)
    printf "${G}✅ Tor aktif${N} ${D}(IP: $TOR_IP)${N}\n"
    TOR_AVAILABLE=1
else
    printf "${Y}⚠️  Tor kapalı${N}\n"
    TOR_AVAILABLE=0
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
    
    printf "${W}${BOLD}👥 Her like'ta follow da yapılsın mı? ${N}${D}(e/h, varsayılan: e)${N}: "
    read -r FOLLOW_ANSWER
    DO_FOLLOW=0
    [ "$FOLLOW_ANSWER" != "h" ] && DO_FOLLOW=1
    
    printf "${W}${BOLD}⏳ Bekleme ${N}${D}(saniye, varsayılan: 3)${N}: "
    read -r SLEEP_SEC
    [ -z "$SLEEP_SEC" ] && SLEEP_SEC=3
    
    echo ""
    dline
    printf "${W}${BOLD}🚀 Başlıyor...${N}\n"
    printf "${D}   Hedef: $TARGET | Story: $STORY_COUNT | Like: $LIKE_COUNT${N}\n"
    printf "${D}   Follow: $([ "$DO_FOLLOW" = "1" ] && echo "Evet" || echo "Hayır") | Tor: $([ "$TOR_AVAILABLE" = "1" ] && echo "Evet" || echo "Hayır")${N}\n"
    dline
    echo ""
    
    TOTAL_LIKE=0; TOTAL_FOLLOW=0; FAILED=0; IP_LIMIT=0
    STORY_ARRAY=($(echo "$STORIES" | cut -d'|' -f1))
    STORY_COUNT=${#STORY_ARRAY[@]}
    
    for i in $(seq 1 "$LIKE_COUNT"); do
        STORY_IDX=$(( (i - 1) % STORY_COUNT ))
        STORY_ID=${STORY_ARRAY[$STORY_IDX]}
        
        # ─── FOLLOW ───
        if [ "$DO_FOLLOW" = "1" ]; then
            F_RESP=$(send_follow "$TARGET" "$TOR_AVAILABLE")
            F_BODY=$(echo "$F_RESP" | head -n -1)
            
            if echo "$F_BODY" | grep -q '"status": "OK"'; then
                TOTAL_FOLLOW=$((TOTAL_FOLLOW + 1))
                printf "${C}  [%2d/%2d] 👥 Follow ✅${N}\n" "$i" "$LIKE_COUNT"
            elif echo "$F_BODY" | grep -q "err_ip_limit_reached"; then
                printf "${Y}  [%2d/%2d] 👥 Follow ⚠️ IP limiti${N}\n" "$i" "$LIKE_COUNT"
                IP_LIMIT=$((IP_LIMIT + 1))
                # SADECE BURADA NEWNYM
                if [ "$TOR_AVAILABLE" = "1" ]; then
                    printf "${D}     🔄 Tor IP yenileniyor...${N}\n"
                    tor_newnym
                    printf "${D}     Yeni IP: $(tor_ip)${N}\n"
                fi
            elif echo "$F_BODY" | grep -q "already"; then
                printf "${D}  [%2d/%2d] 👥 Follow (zaten takip ediyor)${N}\n" "$i" "$LIKE_COUNT"
            else
                printf "${R}  [%2d/%2d] 👥 Follow ❌${N}\n" "$i" "$LIKE_COUNT"
            fi
            sleep 1
        fi
        
        # ─── LIKE ───
        RESP=$(send_like "$STORY_ID" "$TOR_AVAILABLE")
        CODE=$(echo "$RESP" | tail -1 | cut -d: -f2)
        BODY=$(echo "$RESP" | head -n -1)
        
        if echo "$BODY" | grep -q '"status": "OK"'; then
            TOTAL_LIKE=$((TOTAL_LIKE + 1))
            printf "${G}  [%2d/%2d] ❤️  Like ✅ Story %s${N}\n" "$i" "$LIKE_COUNT" "$STORY_ID"
        elif echo "$BODY" | grep -q "err_ip_limit_reached"; then
            IP_LIMIT=$((IP_LIMIT + 1))
            printf "${Y}  [%2d/%2d] ❤️  Like ⚠️ IP limiti${N}\n" "$i" "$LIKE_COUNT"
            
            # SADECE BURADA NEWNYM
            if [ "$TOR_AVAILABLE" = "1" ]; then
                printf "${D}     🔄 Tor IP yenileniyor...${N}\n"
                tor_newnym
                printf "${D}     Yeni IP: $(tor_ip)${N}\n"
                RESP=$(send_like "$STORY_ID" "1")
                BODY=$(echo "$RESP" | head -n -1)
                if echo "$BODY" | grep -q '"status": "OK"'; then
                    TOTAL_LIKE=$((TOTAL_LIKE + 1))
                    IP_LIMIT=$((IP_LIMIT - 1))
                    printf "${G}     ✅ Tor ile başarılı${N}\n"
                fi
            fi
        else
            FAILED=$((FAILED + 1))
            printf "${R}  [%2d/%2d] ❤️  Like ❌ HTTP $CODE${N}\n" "$i" "$LIKE_COUNT"
        fi
        sleep "$SLEEP_SEC"
    done
    
    echo ""
    dline
    printf "${W}${BOLD}📊 SONUÇ${N}\n"
    dline
    printf "${C}   👥 Follow:    $TOTAL_FOLLOW${N}\n"
    printf "${G}   ❤️  Like:      $TOTAL_LIKE${N}\n"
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
