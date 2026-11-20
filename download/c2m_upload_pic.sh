#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"
FILENAME="${3}"

if [ -z "$FILENAME" ]; then
  echo "Kullanım: $0 <nick> <password> <filename>"
  exit 1
fi

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

CHECKSUM=$(python3 -c "
import sys
n,o,p,f = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = f + '|' + n + '|' + o + '|' + p + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$NICK" "$O" "$PASSWORD" "$FILENAME")

echo "nick     = $NICK"
echo "filename = $FILENAME"
echo "o        = $O"
echo "checksum = $CHECKSUM"

curl -s --http2 -L -X POST "https://api.c2me.cc/b/presigned_upload_user_picture?filename=$FILENAME&nick=$NICK&password=$PASSWORD&o=$O&checksum=$CHECKSUM" \
  -H "User-Agent: $UA" \
  -H 'Accept-Encoding: gzip' \
  -H 'content-length: 0' --compressed \
  -w "\nHTTP: %{http_code}\n"
