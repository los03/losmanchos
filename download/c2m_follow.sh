#!/data/data/com.termux/files/usr/bin/bash
# C2ME Follow - Kullanıcı takip et

NICK="${1:-user1794025977}"
PASSWORD="${2:-asddsa03}"
TARGET="${3:-kpekegtmen}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

# Checksum: follow_nick|nick|o|password|
CK=$(python3 -c "
import sys
t, n, o, p = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = t + '|' + n + '|' + o + '|' + p + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$TARGET" "$NICK" "$O" "$PASSWORD")

echo "nick     = $NICK"
echo "target   = $TARGET"
echo "o        = $O"
echo "checksum = $CK"

curl -s --http2 --location --request GET "https://api.c2me.cc/b/follow?follow_nick=$TARGET&nick=$NICK&password=$PASSWORD&o=$O&checksum=$CK" \
  -H "User-Agent: $UA" \
  -H 'Accept-Encoding: gzip' --compressed \
  -w "\nHTTP: %{http_code}\n"
