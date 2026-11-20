#!/data/data/com.termux/files/usr/bin/bash
# C2ME Like + Follow - Beğendikçe hesap oluştur + takip et

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; M='\033[0;35m'
C='\033[0;36m'; W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; BOLD='\033[1m'

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TOR_SOCKS="127.0.0.1:9052"
TOR_CTRL="127.0.0.1:9053"
ACCOUNTS_FILE="$HOME/c2m_accounts.txt"
FOLLOWED_FILE="$HOME/c2m_followed.txt"

line() { printf "${D}%s${N}\n" "────────────────────────────────────────────────────"; }
dline() { printf "${D}%s${N}\n" "════════════════════════════════════════════════════"; }

banner() {
    clear
    printf "${M}${BOLD}"
    echo "  ╔══════════════════════════════════════════════╗"
    echo "  ║       LIKE + FOLLOW  v2.0                    ║"
    echo "  ║       Beğendikçe hesap aç + takip et         ║"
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

init_files() {
    touch "$ACCOUNTS_FILE" "$FOLLOWED_FILE"
}

save_account() {
    local nick="$1" pw="$2"
    if ! grep -q "^$nick|" "$ACCOUNTS_FILE" 2>/dev/null; then
        echo "$nick|$pw" >> "$ACCOUNTS_FILE"
    fi
}

save_followed() {
    echo "$1|$2|$(date +%s)" >> "$FOLLOWED_FILE"
}

tor_ready() {
    curl -s --max-time 10 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null | grep -qE "^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$"
}

tor_ip() {
    curl -s --max-time 20 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null
}

tor_newnym() {
    if command -v nc &> /dev/null; then
        echo -e 'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT' | nc 127.0.0.1 9053 > /dev/null 2>&1
    else
        python3 -c "
import socket, time
s = socket.socket()
s.settimeout(5)
try:
    s.connect(('127.0.0.1', 9053))
    s.send(b'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT\r\n')
    time.sleep(1)
except: pass
finally: s.close()
" 2>/dev/null
    fi
    sleep 10
}

# ─── Hesap oluştur ───
register_account() {
    local username="$1" pw="$2" email="$3" device="${4:-}"
    local o=$(gen_o)

    # device_id boşsa rastgele üret
    if [ -z "$device" ]; then
        device=$(python3 -c "import secrets; print(secrets.token_hex(8))")
    fi

    local s="$device|$email|$o|$pw|$username|"
    local ck=$(calc_checksum "$s")
    local email_enc=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$email")

    # Register Tor'suz
    local resp=$(curl -s --http2 -X POST "https://api.c2me.cc/b/register?password=$pw&device_id=$device&checksum=$ck&email=$email_enc&username=$username&o=$o" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed)

    if echo "$resp" | grep -q '"status": "OK"'; then
        save_account "$username" "$pw"
        echo "$username|$pw"
        return 0
    else
        echo "ERR:$resp"
        return 1
    fi
}

# ─── Follow ───
follow_user() {
    local nick="$1" pw="$2" target="$3"
    local o=$(gen_o)
    local ck=$(calc_checksum "$target" "$nick" "$o" "$pw")

    local resp=$(curl -s --http2 -X GET "https://api.c2me.cc/b/follow?follow_nick=$target&nick=$nick&password=$pw&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed)

    if echo "$resp" | grep -q '"status": "OK"'; then
        save_followed "$nick" "$target"
        return 0
    else
        return 1
    fi
}

# ─── Like ───
like_story() {
    local nick="$1" pw="$2" story_id="$3"
    local o=$(gen_o)
    local ck=$(calc_checksum "$nick" "$o" "$pw" "$story_id")

    # Like Tor üzerinden (IP limiti için)
    local proxy=""
    if [ "$TOR_AVAILABLE" = "1" ]; then
        proxy="--socks5 $TOR_SOCKS"
    fi

    local resp=$(curl -s --http2 $proxy -X POST "https://api.c2me.cc/b/like_story?story_id=$story_id&nick=$nick&password=$pw&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed)

    if echo "$resp" | grep -q '"status": "OK"'; then
        return 0
    elif echo "$resp" | grep -q "err_ip_limit_reached"; then
        return 2
    else
        return 1
    fi
}

# ─── Story çekme ───
fetch_stories() {
    local target="$1"
    local o=$(gen_o)
    local ck=$(python3 -c "
import sys
n, o, p, t = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = n + '|' + o + '|' + p + '|' + t + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "48328" "$o" "asddsa03" "$target")
    curl -s --max-time 15 \
        "https://api.c2me.cc/b/get_user_info?user=$target&nick=48328&password=asddsa03&o=$o&checksum=$ck" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed 2>/dev/null | \
    python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    for s in data.get('stories', []):
        print(f\"{s.get('story_id')}|{s.get('type','?')}|{s.get('like_count',0)}\")
except: pass
" 2>/dev/null
}

# ═══════════════════════════════════════════════════════
# ANA PROGRAM
# ═══════════════════════════════════════════════════════
init_files
banner

if tor_ready; then
    printf "${G}✅ Tor aktif${N} ${D}(IP: $(tor_ip))${N}\n"
    TOR_AVAILABLE=1
else
    printf "${Y}⚠️  Tor kapalı${N}\n"
    TOR_AVAILABLE=0
fi
line
echo ""

printf "${W}${BOLD}🎯 Hedef kullanıcı: ${N}"
read -r TARGET
[ -z "$TARGET" ] && { echo -e "${R}❌ Boş!${N}"; exit 1; }

printf "\n${C}🔍 ${BOLD}$TARGET${N}${C} story'leri aranıyor...${N}\n"
STORIES=$(fetch_stories "$TARGET")

if [ -z "$STORIES" ]; then
    echo -e "${R}❌ Story bulunamadı${N}"
    exit 1
fi

STORY_ARRAY=($(echo "$STORIES" | cut -d'|' -f1))
STORY_COUNT=${#STORY_ARRAY[@]}
echo -e "${G}✅ $STORY_COUNT story bulundu${N}"

printf "${W}${BOLD}❤️  Kaç like? ${N}${D}(varsayılan: $STORY_COUNT)${N}: "
read -r LIKE_COUNT
[ -z "$LIKE_COUNT" ] && LIKE_COUNT=$STORY_COUNT

printf "${W}${BOLD}👥 Her like'ta follow? ${N}${D}(e/h, varsayılan: e)${N}: "
read -r DO_FOLLOW
[ "$DO_FOLLOW" != "h" ] && DO_FOLLOW=1 || DO_FOLLOW=0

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

TOTAL_LIKE=0; TOTAL_FOLLOW=0; IP_LIMIT=0; FAILED=0

for i in $(seq 1 "$LIKE_COUNT"); do
    STORY_IDX=$(( (i - 1) % STORY_COUNT ))
    STORY_ID=${STORY_ARRAY[$STORY_IDX]}

    # Her like için yeni hesap oluştur
    TS=$(date +%s | tail -c 7)
    RANDOM_USER="u${TS}$(python3 -c "import random; print(random.randint(10,99))")"
    RANDOM_EMAIL="t${TS}@t.com"

    echo -e "${D}  [$i/$LIKE_COUNT] Hesap oluşturuluyor: $RANDOM_USER${N}"

    REG_RESULT=$(register_account "$RANDOM_USER" "asddsa03" "$RANDOM_EMAIL" "")

    if echo "$REG_RESULT" | grep -q "^ERR:"; then
        echo -e "${R}     ❌ Kayıt hatası: $(echo "$REG_RESULT" | cut -c5-)${N}"
        FAILED=$((FAILED + 1))
        sleep "$SLEEP_SEC"
        continue
    fi

    IFS='|' read -r ACC_NICK ACC_PW <<< "$REG_RESULT"
    echo -e "${G}     ✅ Hesap: $ACC_NICK${N}"

    # Follow
    if [ "$DO_FOLLOW" = "1" ]; then
        if follow_user "$ACC_NICK" "$ACC_PW" "$TARGET"; then
            TOTAL_FOLLOW=$((TOTAL_FOLLOW + 1))
            echo -e "${C}     👥 Follow: ✅${N}"
        else
            echo -e "${Y}     👥 Follow: ⚠️${N}"
        fi
        sleep 1
    fi

    # Like
    like_story "$ACC_NICK" "$ACC_PW" "$STORY_ID"
    RESULT=$?

    if [ "$RESULT" = "0" ]; then
        TOTAL_LIKE=$((TOTAL_LIKE + 1))
        echo -e "${G}     ❤️  Like: ✅ ($STORY_ID)${N}"
    elif [ "$RESULT" = "2" ]; then
        IP_LIMIT=$((IP_LIMIT + 1))
        echo -e "${Y}     ❤️  Like: ⚠️ IP limiti${N}"
        if [ "$TOR_AVAILABLE" = "1" ]; then
            echo -e "${D}        🔄 NEWNYM...${N}"
            tor_newnym
            like_story "$ACC_NICK" "$ACC_PW" "$STORY_ID" && TOTAL_LIKE=$((TOTAL_LIKE + 1)) && echo -e "${G}        ✅ Tor ile başarılı${N}"
        fi
    else
        FAILED=$((FAILED + 1))
        echo -e "${R}     ❌ Like: başarısız${N}"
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
printf "${W}   📁 Hesaplar:  $ACCOUNTS_FILE${N}\n"
dline
