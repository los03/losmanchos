#!/data/data/com.termux/files/usr/bin/bash
# C2ME API - Ozet script
# Kullanim: ~/c2m_all_in_one.sh <komut> [parametreler]

R='\033[0;31m'; G='\033[0;32m'; C='\033[0;36m'; N='\033[0m'
UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
TOR_SOCKS="127.0.0.1:9052"
TOR_CTRL="127.0.0.1:9053"
BASE="https://api.c2me.cc"

gen_o() {
  python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))"
}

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
  local pw nick
  pw=$(python3 -c "import secrets; print(secrets.token_hex(20))")
  nick="anon-$(python3 -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:15])" "$pw")"
  echo "$nick|$pw"
}

verify_anon() {
  local nick="$1" pw="$2" expected
  expected="anon-$(python3 -c "import hashlib,sys; print(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:15])" "$pw")"
  if [ "$nick" = "$expected" ]; then
    echo "OK"
    return 0
  else
    echo "FAIL (beklenen: $expected)"
    return 1
  fi
}

tor_ready() {
  curl -s --max-time 10 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$'
}

tor_ip() {
  curl -s --max-time 20 --socks5 "$TOR_SOCKS" https://api.ipify.org 2>/dev/null
}

tor_newnym() {
  if command -v nc >/dev/null 2>&1; then
    printf 'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT\r\n' | nc 127.0.0.1 9053 >/dev/null 2>&1
  else
    python3 -c "
import socket, time
s = socket.socket(); s.settimeout(5)
try:
    s.connect(('127.0.0.1', 9053))
    s.send(b'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT\r\n')
    time.sleep(1)
except Exception:
    pass
finally:
    s.close()
" 2>/dev/null
  fi
  sleep 10
}

# -- Komutlar --
cmd_shuffle() {
  local nick="$1" pw="$2" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw")
  echo -e "${C}Shuffle: $nick${N}"
  curl -s --http2 -X GET "$BASE/b/shuffle?nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_me() {
  local nick="$1" pw="$2" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw")
  echo -e "${C}Kendi profil: $nick${N}"
  curl -s --http2 -X GET "$BASE/b/get_me_bio_with_idle?nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_bio() {
  local nick="$1" pw="$2" target="$3" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw")
  echo -e "${C}Bio: $target (bakan: $nick)${N}"
  curl -s --http2 -X GET "$BASE/b/get_bio_with_idle?enabled_check=1&u=$target&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_userinfo() {
  local nick="$1" pw="$2" target="$3" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw" "$target")
  echo -e "${C}Kullanici bilgisi: $target${N}"
  curl -s --http2 -X GET "$BASE/b/get_user_info?user=$target&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_like() {
  local nick="$1" pw="$2" story_id="$3" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw" "$story_id")
  echo -e "${C}Like: story $story_id (nick: $nick)${N}"
  curl -s --http2 -X POST "$BASE/b/like_story?story_id=$story_id&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_tags() {
  local nick="$1" pw="$2" tag="$3" tags_json tags_enc o ck
  tags_json="[\"$tag\"]"
  tags_enc=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$tags_json")
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw" "$tags_json")
  echo -e "${C}Etiket ekle: $tag${N}"
  curl -s --http2 -X POST "$BASE/b/set_tags?tags=$tags_enc&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_frames() {
  local nick="$1" pw="$2" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw")
  echo -e "${C}Tum profil cerceveleri${N}"
  curl -s --http2 -X GET "$BASE/b/get_all_profile_frames?nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_myframes() {
  local nick="$1" pw="$2" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw")
  echo -e "${C}Kullanicinin cerceveleri${N}"
  curl -s --http2 -X GET "$BASE/b/get_profile_frames?nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_event() {
  local nick="$1" pw="$2" event="${3:-c6a0debb1401cedf}" device="${4:-c6a0debb1401cedf}" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw")
  echo -e "${C}Event: $event${N}"
  curl -s --http2 -X POST "$BASE/b/add_event?event_name=$event&device_id=$device&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_video() {
  local nick="$1" pw="$2" o ck
  o=$(gen_o); ck=$(calc_checksum "$nick" "$o" "$pw")
  echo -e "${C}Voximplant kimligi${N}"
  curl -s --http2 -X POST "$BASE/b/video_call_credential?nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_presigned() {
  local nick="$1" pw="$2" ext="${3:-.jpg}" ext_enc o ck
  ext_enc=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$ext")
  o=$(gen_o); ck=$(calc_checksum "$ext" "$nick" "$o" "$pw")
  echo -e "${C}Presigned URL: $ext${N}"
  curl -s --http2 -X GET "$BASE/b/get_presigned_url?extension=$ext_enc&nick=$nick&password=$pw&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_features() {
  local app="${1:-android}" device="${2:-c6a0debb1401cedf}" o ck
  o=$(gen_o); ck=$(calc_checksum "$o")
  echo -e "${C}Feature flags${N}"
  curl -s --http2 -X GET "$BASE/b/features?app=$app&device_id=$device&o=$o&checksum=$ck" \
    -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
    -w "\nHTTP: %{http_code}\n"
}

cmd_anon() {
  local count="${1:-1}" i nick pw
  echo -e "${C}Anon kimlik uret: $count adet${N}"
  for i in $(seq 1 "$count"); do
    IFS='|' read -r nick pw <<< "$(gen_anon)"
    echo "Anon $i:"
    echo "  Nick:   $nick"
    echo "  Sifre:  $pw"
    echo "  Dogrula: $(verify_anon "$nick" "$pw")"
    echo ""
  done
}

cmd_tor() {
  echo -e "${C}Tor durumu${N}"
  if tor_ready; then
    echo -e "${G}Tor aktif${N}"
    echo "IP: $(tor_ip)"
  else
    echo -e "${R}Tor kapali${N}"
  fi
}

cmd_newnym() {
  local ip1 ip2
  ip1=$(tor_ip); echo "Eski IP: $ip1"
  tor_newnym
  ip2=$(tor_ip); echo "Yeni IP: $ip2"
  if [ "$ip1" != "$ip2" ]; then echo -e "${G}Degisti${N}"; else echo -e "${R}Degismedi${N}"; fi
}

cmd_help() {
  cat <<EOF
C2ME API Ozet
Kullanim: ~/c2m_all_in_one.sh <komut> [parametreler]

Komutlar:
  shuffle <nick> <pw>
  me <nick> <pw>
  bio <nick> <pw> <target>
  userinfo <nick> <pw> <target>
  like <nick> <pw> <story_id>
  tags <nick> <pw> <tag>
  frames <nick> <pw>
  myframes <nick> <pw>
  event <nick> <pw> [event] [device]
  video <nick> <pw>
  presigned <nick> <pw> [ext]
  features [app] [device]
  anon [count]
  tor
  newnym
  help

Ornekler:
  ~/c2m_all_in_one.sh anon 3
  ~/c2m_all_in_one.sh me 48328 asddsa03
  ~/c2m_all_in_one.sh tor
EOF
}

# -- Yonlendirme --
CMD="$1"; shift
case "$CMD" in
  shuffle)    cmd_shuffle "$@" ;;
  me)         cmd_me "$@" ;;
  bio)        cmd_bio "$@" ;;
  userinfo)   cmd_userinfo "$@" ;;
  like)       cmd_like "$@" ;;
  tags)       cmd_tags "$@" ;;
  frames)     cmd_frames "$@" ;;
  myframes)   cmd_myframes "$@" ;;
  event)      cmd_event "$@" ;;
  video)      cmd_video "$@" ;;
  presigned)  cmd_presigned "$@" ;;
  features)   cmd_features "$@" ;;
  anon)       cmd_anon "$@" ;;
  tor)        cmd_tor ;;
  newnym)     cmd_newnym ;;
  help|*)     cmd_help ;;
esac
