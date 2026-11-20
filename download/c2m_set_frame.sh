#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-darkgothnox}"
PASSWORD="${2:-asddsa03}"
FRAME_ID="${3:-9}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

CK=$(python3 -c "
import sys
frame_id, nick, o, pw = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = frame_id + '|' + nick + '|' + o + '|' + pw + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$FRAME_ID" "$NICK" "$O" "$PASSWORD")

echo "nick     = $NICK"
echo "frame_id = $FRAME_ID"
echo "o        = $O"
echo "checksum = $CK"

curl -s --http2 -X POST "https://api.c2me.cc/b/set_profile_frame?frame_id=$FRAME_ID&nick=$NICK&password=$PASSWORD&o=$O&checksum=$CK" \
  -H "User-Agent: $UA" \
  -H 'content-length: 0' \
  -H 'Accept-Encoding: gzip' --compressed \
  -w "\nHTTP: %{http_code}\n"
