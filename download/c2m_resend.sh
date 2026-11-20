#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-anon-0e776ae89d43a39}"
MESSAGE_TYPE="${2:-text}"
TYPE="${3:-auto}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

CHECKSUM=$(python3 -c "
import sys
nick, o = sys.argv[1:3]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = nick + '|' + o + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$NICK" "$O")

echo "nick         = $NICK"
echo "message_type = $MESSAGE_TYPE"
echo "type         = $TYPE"
echo "o            = $O"
echo "checksum     = $CHECKSUM"

curl -s --http2 -L -X POST "https://api.c2me.cc/b/add_message_resend_event?nick=$NICK&message_type=$MESSAGE_TYPE&type=$TYPE&o=$O&checksum=$CHECKSUM" \
  -H "User-Agent: $UA" \
  -H 'Accept-Encoding: gzip' \
  -H 'content-length: 0' --compressed \
  -w "\nHTTP: %{http_code}\n"
