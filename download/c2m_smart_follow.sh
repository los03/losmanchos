#!/data/data/com.termux/files/usr/bin/bash
# C2ME Smart Follow - Başarılı olursa kaydet, olmazsa devam et

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; M='\033[0;35m'
C='\033[0;36m'; W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; BOLD='\033[1m'

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
ACCOUNTS_FILE="$HOME/c2m_accounts.txt"
SUCCESS_FILE="$HOME/c2m_success.txt"

line() { printf "${D}%s${N}\n" "────────────────────────────────────────────────────"; }
dline() { printf "${D}%s${N}\n" "════════════════════════════════════════════════════"; }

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

# ─── Ana döngü ───
TARGET="${1:-kpekegtmen}"
MAX_ATTEMPTS="${2:-10}"

echo -e "${M}${BOLD}╔══════════════════════════════════════════════╗${N}"
echo -e "${M}${BOLD}║       SMART FOLLOW                           ║${N}"
echo -e "${M}${BOLD}╚══════════════════════════════════════════════╝${N}"
echo ""
echo -e "${C}🎯 Hedef: $TARGET${N}"
echo -e "${C}🔄 Max deneme: $MAX_ATTEMPTS${N}"
echo ""

TOTAL_REG=0
TOTAL_FOLLOW=0
FAILED=0

for i in $(seq 1 "$MAX_ATTEMPTS"); do
    echo -e "${W}${BOLD}─── Deneme $i/$MAX_ATTEMPTS ───${N}"

    # Rastgele değerler
    TS=$(date +%s)
    U="user${TS}${i}"
    E="test${TS}${i}@test.com"
    D=$(python3 -c "import secrets; print(secrets.token_hex(8))")
    PW="asddsa03"

    echo -e "${D}   Username: $U${N}"

    # 1. Register
    O=$(gen_o)
    CK=$(calc_checksum "$D" "$E" "$O" "$PW" "$U")
    EMAIL_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$E")

    REG=$(curl -s --http2 -X POST "https://api.c2me.cc/b/register?password=$PW&device_id=$D&checksum=$CK&email=$EMAIL_ENC&username=$U&o=$O" \
        -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed)

    if ! echo "$REG" | grep -q '"status": "OK"'; then
        echo -e "${R}   ❌ Register: $REG${N}"
        FAILED=$((FAILED + 1))
        sleep 3
        continue
    fi

    echo -e "${G}   ✅ Register OK${N}"

    # 2. Hesabı test et (aktif mi?)
    sleep 2
    O2=$(gen_o)
    CK2=$(calc_checksum "$U" "$O2" "$PW")
    ME=$(curl -s --http2 "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$U&password=$PW&o=$O2&checksum=$CK2" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed)

    if echo "$ME" | grep -q "err_authentication"; then
        echo -e "${Y}   ⚠️  Hesap aktif değil (IP limiti)${N}"
        FAILED=$((FAILED + 1))
        sleep 3
        continue
    fi

    echo -e "${G}   ✅ Hesap aktif${N}"
    TOTAL_REG=$((TOTAL_REG + 1))

    # 3. Follow
    O3=$(gen_o)
    CK3=$(calc_checksum "$TARGET" "$U" "$O3" "$PW")
    FOLLOW=$(curl -s --http2 "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$U&password=$PW&o=$O3&checksum=$CK3" \
        -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed)

    if echo "$FOLLOW" | grep -q '"status": "OK"'; then
        echo -e "${G}   ✅ Follow OK${N}"
        TOTAL_FOLLOW=$((TOTAL_FOLLOW + 1))
        echo "$U|$PW|$TARGET" >> "$SUCCESS_FILE"
        echo "$U|$PW" >> "$ACCOUNTS_FILE"
        echo ""
        echo -e "${G}${BOLD}🎉 BAŞARILI!${N}"
        echo -e "${W}Hesap: $U${N}"
        echo -e "${W}Şifre: $PW${N}"
        echo -e "${W}Takip: $TARGET${N}"
        echo ""
        # break YOK - devam et
    elif echo "$FOLLOW" | grep -q "err_already_following"; then
        echo -e "${Y}   ⚠️  Zaten takip ediyor${N}"
        TOTAL_FOLLOW=$((TOTAL_FOLLOW + 1))
        echo "$U|$PW|$TARGET" >> "$SUCCESS_FILE"
        echo "$U|$PW" >> "$ACCOUNTS_FILE"
        echo ""
        echo -e "${G}${BOLD}🎉 BAŞARILI (zaten takip)${N}"
        echo -e "${W}Hesap: $U${N}"
        echo -e "${W}Şifre: $PW${N}"
        echo ""
        break
    else
        echo -e "${R}   ❌ Follow: $FOLLOW${N}"
        FAILED=$((FAILED + 1))
    fi

    sleep 3
done

# ─── Özet ───
echo ""
dline
echo -e "${W}${BOLD}📊 SONUÇ${N}"
dline
echo -e "${G}   ✅ Aktif hesap:  $TOTAL_REG${N}"
echo -e "${G}   👥 Follow:      $TOTAL_FOLLOW${N}"
echo -e "${R}   ❌ Başarısız:   $FAILED${N}"
dline

if [ "$TOTAL_FOLLOW" -gt 0 ]; then
    echo ""
    echo -e "${W}${BOLD}📋 Başarılı hesaplar:${N}"
    tail -5 "$SUCCESS_FILE" | while IFS='|' read -r n p t; do
        echo -e "${C}   $n${N} (şifre: $p, takip: $t)"
    done
fi
