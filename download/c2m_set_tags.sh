#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"
TAGS_RAW="${3:-[\"kars\",\"bipolare\"]}"

# URL encode
TAGS_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$TAGS_RAW")

O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

CHECKSUM=$(python3 -c "
A = 0x1003F
OFF = 0x93
M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = '''${NICK}|${O}|${PASSWORD}|${TAGS_RAW}|'''
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
")

echo "nick     = $NICK"
echo "tags     = $TAGS_RAW"
echo "o        = $O"
echo "checksum = $CHECKSUM"

curl -s -X POST "https://api.c2me.cc/b/set_tags?tags=$TAGS_ENC&nick=$NICK&password=$PASSWORD&o=$O&checksum=$CHECKSUM" \
  -H 'host: api.c2me.cc' \
  -H 'user-agent: Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)' \
  -H 'content-length: 0' \
  -H 'accept-encoding: gzip' --compressed \
  -w "\nHTTP: %{http_code}\n"
