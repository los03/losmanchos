#!/data/data/com.termux/files/usr/bin/bash

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

gen_o() {
  python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))"
}

cksum() {
  python3 -c "
import sys
s = sys.argv[1]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$1"
}

CMD="$1"; shift

case "$CMD" in
  shuffle)
    NICK="$1"; PW="$2"
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/shuffle?nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  me)
    NICK="$1"; PW="$2"
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  bio)
    NICK="$1"; PW="$2"; TARGET="$3"; ENABLED="${4:-1}"
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/get_bio_with_idle?enabled_check=$ENABLED&u=$TARGET&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  userinfo)
    NICK="$1"; PW="$2"; TARGET="$3"
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|$TARGET|")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/get_user_info?user=$TARGET&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  features)
    APP="${1:-android}"; DEVICE="${2:-c6a0debb1401cedf}"
    O=$(gen_o); CK=$(cksum "$O|")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/features?app=$APP&device_id=$DEVICE&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  like)
    NICK="$1"; PW="$2"; STORY="$3"
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|$STORY|")
    curl -s --http2 -L -X POST "https://api.c2me.cc/b/like_story?story_id=$STORY&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H 'host: api.c2me.cc' -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  tag)
    NICK="$1"; PW="$2"; TAG="$3"
    TJ="[\"$TAG\"]"
    TE=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$TJ")
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|$TJ|")
    curl -s --http2 -L -X POST "https://api.c2me.cc/b/set_tags?tags=$TE&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H 'host: api.c2me.cc' -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  event)
    NICK="$1"; PW="$2"; EVENT="${3:-first_login}"; DEVICE="${4:-c6a0debb1401cedf}"
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|")
    curl -s --http2 -L -X POST "https://api.c2me.cc/b/add_event?event_name=$EVENT&device_id=$DEVICE&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  video)
    NICK="$1"; PW="$2"
    O=$(gen_o); CK=$(cksum "$NICK|$O|$PW|")
    curl -s --http2 -L -X POST "https://api.c2me.cc/b/video_call_credential?nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  presigned)
    NICK="$1"; PW="$2"; EXT="${3:-.jpg}"
    O=$(gen_o); CK=$(cksum "$EXT|$NICK|$O|$PW|")
    EE=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$EXT")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/get_presigned_url?extension=$EE&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  setpic)
    NICK="$1"; PW="$2"; FILENAME="$3"
    O=$(gen_o); CK=$(cksum "$FILENAME|$NICK|$O|$PW|")
    curl -s --http2 -L -X POST "https://api.c2me.cc/b/presigned_upload_user_picture?filename=$FILENAME&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  resend)
    NICK="$1"; MT="${2:-text}"; T="${3:-auto}"
    O=$(gen_o); CK=$(cksum "$NICK|$O|")
    curl -s --http2 -L -X POST "https://api.c2me.cc/b/add_message_resend_event?nick=$NICK&message_type=$MT&type=$T&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'content-length: 0' -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  search)
    S="$1"
    SE=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$S")
    O=$(gen_o); CK=$(cksum "$O|")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/search?s=$SE&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  filter)
    NICK="$1"; PW="$2"; AS="${3:-17}"; AE="${4:-35}"; C="${5:-TR}"; G="${6:-f}"
    O=$(gen_o); CK=$(cksum "$AS|$AE|$C|$G|$NICK|$O|$PW|")
    curl -s --http2 -L -X GET "https://api.c2me.cc/b/shuffle_filter?age_start=$AS&country=$C&gender=$G&age_stop=$AE&nick=$NICK&password=$PW&o=$O&checksum=$CK" \
      -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed -w "\nHTTP: %{http_code}\n"
    ;;
  *)
    echo "Komutlar: shuffle, me, bio, userinfo, features, like, tag, event, video, presigned, setpic, resend, search, filter"
    ;;
esac
