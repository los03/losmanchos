#!/data/data/com.termux/files/usr/bin/bash
# C2ME Register + Follow
# Kullanıcı üretir ve hedefi takip eder. Like YOK.

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; M='\033[0;35m'
C='\033[0;36m'; W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; BOLD='\033[1m'

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
ACCOUNTS_FILE="$HOME/c2m_accounts.txt"
FOLLOWED_FILE="$HOME/c2m_followed.txt"

line() { printf "${D}%s${N}\n" "────────────────────────────────────────────────────"; }
dline() { printf "${D}%s${N}\n" "════════════════════════════════════════════════════"; }

banner() {
    clear
    printf "${M}${BOLD}"
    echo "  ╔══════════════════════════════════════════════╗"
    echo "  ║       REGISTER + FOLLOW  v1.0                ║"
    echo "  ║       Sadece hesap + takip                   ║"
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

# ─── Register (Tor'suz, rastgele device_id, kısa username) ───
register_account() {
    local username="$1" pw="$2" email="$3"
    local device=$(python3 -c "import secrets; print(secrets.token_hex(8))")
    local o=$(gen_o)
    local s="$device|$email|$o|$pw|$username|"
    local ck=$(calc_checksum "$s")
    local email_enc=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$email")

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

# ═══════════════════════════════════════════════════════
# ANA PROGRAM
# ═══════════════════════════════════════════════════════
init_files
banner

# Hedef kullanıcı
printf "${W}${BOLD}🎯 Hedef kullanıcı: ${N}"
read -r TARGET
[ -z "$TARGET" ] && { echo -e "${R}❌ Boş!${N}"; exit 1; }

# Kaç hesap
printf "${W}${BOLD}👥 Kaç hesap oluşturulsun? ${N}${D}(varsayılan: 5)${N}: "
read -r COUNT
[ -z "$COUNT" ] && COUNT=5

# Bekleme
printf "${W}${BOLD}⏳ Bekleme ${N}${D}(saniye, varsayılan: 3)${N}: "
read -r SLEEP_SEC
[ -z "$SLEEP_SEC" ] && SLEEP_SEC=3

# Follow yapılsın mı?
printf "${W}${BOLD}👥 Her hesap hedefi takip etsin mi? ${N}${D}(e/h, varsayılan: e)${N}: "
read -r DO_FOLLOW
[ "$DO_FOLLOW" != "h" ] && DO_FOLLOW=1 || DO_FOLLOW=0

echo ""
dline
printf "${W}${BOLD}🚀 Başlıyor...${N}\n"
printf "${D}   Hedef: $TARGET | Hesap: $COUNT | Follow: $([ "$DO_FOLLOW" = "1" ] && echo "Evet" || echo "Hayır")${N}\n"
dline
echo ""

TOTAL_REG=0; TOTAL_FOLLOW=0; FAILED=0

for i in $(seq 1 "$COUNT"); do
    # Kısa username üret
    TS=$(date +%s | cut -c8-12)
    RAND=$(python3 -c "import random; print(random.randint(10,99))")
    RANDOM_USER="u${TS}${RAND}"

    # Kısa email
    RANDOM_EMAIL="t${TS}${RAND}@t.com"

    echo -e "${D}  [$i/$COUNT] Hesap oluşturuluyor: $RANDOM_USER${N}"

    REG_RESULT=$(register_account "$RANDOM_USER" "asddsa03" "$RANDOM_EMAIL")

    if echo "$REG_RESULT" | grep -q "^ERR:"; then
        echo -e "${R}     ❌ Kayıt hatası: $(echo "$REG_RESULT" | cut -c5-)${N}"
        FAILED=$((FAILED + 1))

        # İlk 3 hata = IP limiti
        if [ "$FAILED" -ge 3 ]; then
            echo ""
            echo -e "${Y}╔════════════════════════════════════════════╗${N}"
            echo -e "${Y}║  ⚠️  IP LİMİTİ!                           ║${N}"
            echo -e "${Y}║  Çözüm:                                    ║${N}"
            echo -e "${Y}║  1. Uçak modu aç/kapat (yeni IP)          ║${N}"
            echo -e "${Y}║  2. Mobil veriye geç                       ║${N}"
            echo -e "${Y}║  3. 1 saat bekle                          ║${N}"
            echo -e "${Y}╚════════════════════════════════════════════╝${N}"
            echo ""
            break
        fi

        sleep "$SLEEP_SEC"
        continue
    fi

    IFS='|' read -r ACC_NICK ACC_PW <<< "$REG_RESULT"
    TOTAL_REG=$((TOTAL_REG + 1))
    echo -e "${G}     ✅ Hesap: $ACC_NICK${N}"

    # Follow
    if [ "$DO_FOLLOW" = "1" ]; then
        if follow_user "$ACC_NICK" "$ACC_PW" "$TARGET"; then
            TOTAL_FOLLOW=$((TOTAL_FOLLOW + 1))
            echo -e "${C}     👥 Follow: ✅${N}"
        else
            echo -e "${Y}     👥 Follow: ⚠️${N}"
        fi
    fi

    sleep "$SLEEP_SEC"
done

echo ""
dline
printf "${W}${BOLD}📊 SONUÇ${N}\n"
dline
printf "${G}   ✅ Hesap:     $TOTAL_REG${N}\n"
printf "${C}   👥 Follow:    $TOTAL_FOLLOW${N}\n"
printf "${R}   ❌ Başarısız: $FAILED${N}\n"
printf "${W}   📁 Hesaplar:  $ACCOUNTS_FILE${N}\n"
printf "${W}   📁 Follow:    $FOLLOWED_FILE${N}\n"
dline
