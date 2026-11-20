#!/data/data/com.termux/files/usr/bin/bash
# C2ME Interaktif Menu

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
BASE="https://api.c2me.cc"
R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'; N='\033[0m'

gen_o() {
  python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))"
}

calc_ck() {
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

# --- Islemler ---

do_me() {
  local nick="$1" pw="$2" o ck
  o=$(gen_o); ck=$(calc_ck "$nick" "$o" "$pw")
  curl -s --http2 -X GET "$BASE/b/get_me_bio_with_idle?nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed
}

do_userinfo() {
  local nick="$1" pw="$2" target="$3" o ck
  o=$(gen_o); ck=$(calc_ck "$nick" "$o" "$pw" "$target")
  curl -s --http2 -X GET "$BASE/b/get_user_info?user=$target&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed
}

do_like() {
  local nick="$1" pw="$2" story_id="$3" o ck
  o=$(gen_o); ck=$(calc_ck "$nick" "$o" "$pw" "$story_id")
  curl -s --http2 -X POST "$BASE/b/like_story?story_id=$story_id&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed
}

do_follow() {
  local nick="$1" pw="$2" target="$3" o ck
  o=$(gen_o); ck=$(calc_ck "$target" "$nick" "$o" "$pw")
  curl -s --http2 -X GET "$BASE/b/follow?follow_nick=$target&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed
}

# --- Menu ---

main_menu() {
  clear
  echo -e "${C}═══════════════════════════════════════${N}"
  echo -e "${C}        C2ME INTERAKTIF MENU          ${N}"
  echo -e "${C}═══════════════════════════════════════${N}"
  echo ""
  echo -e "  ${Y}Giris yapilmis hesap:${N} ${G}$NICK${N}"
  echo ""
  echo "  [1] Kendi profilimi goster (me)"
  echo "  [2] Baska kullanici bilgisi (userinfo)"
  echo "  [3] Story begen (like)"
  echo "  [4] Kullanici takip et (follow)"
  echo "  [5] Hesap degistir"
  echo "  [0] Cikis"
  echo ""
  read -p "Secim: " SECIM
  case "$SECIM" in
    1) do_me "$NICK" "$PW" | python3 -m json.tool 2>/dev/null || do_me "$NICK" "$PW" ;;
    2) read -p "Hedef kullanici adi: " T; do_userinfo "$NICK" "$PW" "$T" | python3 -m json.tool 2>/dev/null || do_userinfo "$NICK" "$PW" "$T" ;;
    3) read -p "Story ID: " S; do_like "$NICK" "$PW" "$S" ;;
    4) read -p "Takip edilecek kullanici: " T; do_follow "$NICK" "$PW" "$T" ;;
    5) login ;;
    0) exit 0 ;;
    *) echo "Gecersiz secim" ;;
  esac
  echo ""
  read -p "Devam etmek icin Enter..." _
  main_menu
}

login() {
  clear
  echo -e "${C}═══════════════════════════════════════${N}"
  echo -e "${C}            C2ME GIRIS                ${N}"
  echo -e "${C}═══════════════════════════════════════${N}"
  read -p "Kullanici adi: " NICK
  read -s -p "Sifre: " PW
  echo ""
  echo -e "${Y}Dogrulaniyor...${N}"
  RESULT=$(do_me "$NICK" "$PW")
  if echo "$RESULT" | grep -q '"nick"'; then
    echo -e "${G}Giris basarili!${N}"
    sleep 1
    main_menu
  else
    echo -e "${R}Giris basarisiz: $RESULT${N}"
    read -p "Tekrar dene? (e/h): " ANS
    [ "$ANS" = "e" ] && login || exit 1
  fi
}

# Baslat
login
