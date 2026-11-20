#!/data/data/com.termux/files/usr/bin/bash
NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"
UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")
CHECKSUM=$(python3 -c "
import sys
nick, o, pw = sys.argv[1:4]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = nick + '|' + o + '|' + pw + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$NICK" "$O" "$PASSWORD")
echo "nick=$NICK o=$O checksum=$CHECKSUM"
curl -s --http2 -L -X GET "https://api.c2me.cc/b/get_me_bio_with_idle?nick=$NICK&password=$PASSWORD&o=$O&checksum=$CHECKSUM" \
  -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed \
  -w "\nHTTP: %{http_code}\n"
