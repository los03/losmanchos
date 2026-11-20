#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"
shift 2

# Kalan argümanlar etiket listesi
TAGS=("$@")

if [ ${#TAGS[@]} -eq 0 ]; then
  echo "Kullanım: $0 <nick> <password> etiket1 etiket2 ..."
  exit 1
fi

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

for TAG in "${TAGS[@]}"; do
  TAGS_JSON="[\"$TAG\"]"
  TAGS_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$TAGS_JSON")

  O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

  CHECKSUM=$(python3 -c "
A = 0x1003F
OFF = 0x93
M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = '''${NICK}|${O}|${PASSWORD}|${TAGS_JSON}|'''
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
")

  RESP=$(curl -s -X POST "https://api.c2me.cc/b/set_tags?tags=$TAGS_ENC&nick=$NICK&password=$PASSWORD&o=$O&checksum=$CHECKSUM" \
    -H 'host: api.c2me.cc' \
    -H "user-agent: $UA" \
    -H 'content-length: 0' \
    -H 'accept-encoding: gzip' --compressed \
    -w "\nHTTP:%{http_code}")

  CODE=$(echo "$RESP" | tail -1 | cut -d: -f2)
  BODY=$(echo "$RESP" | head -n -1)

  if [ "$CODE" = "200" ]; then
    echo "✅ #$TAG -> $BODY"
  else
    echo "❌ #$TAG -> HTTP $CODE | $BODY"
  fi

  sleep 1
done
