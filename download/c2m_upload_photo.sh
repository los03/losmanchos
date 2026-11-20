#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"
FILE="${3}"

if [ -z "$FILE" ] || [ ! -f "$FILE" ]; then
  echo "Kullanım: $0 <nick> <password> <dosya_yolu>"
  echo "Dosya bulunamadı: $FILE"
  exit 1
fi

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
EXT=".${FILE##*.}"

# 1. Presigned URL al
O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")
CHECKSUM=$(python3 -c "
import sys
nick, o, pw, ext = sys.argv[1:5]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = ext + '|' + nick + '|' + o + '|' + pw + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$NICK" "$O" "$PASSWORD" "$EXT")

EXT_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$EXT")

echo "📤 Presigned URL alınıyor..."
RESP=$(curl -s --http2 -L -X GET "https://api.c2me.cc/b/get_presigned_url?extension=$EXT_ENC&nick=$NICK&password=$PASSWORD&o=$O&checksum=$CHECKSUM" \
  -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed)

STATUS=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin).get('status',''))" 2>/dev/null)
if [ "$STATUS" != "OK" ]; then
  echo "❌ Presigned URL alınamadı: $RESP"
  exit 1
fi

S3_URL=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['url'])")
S3_KEY=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['fields']['key'])")
S3_ALGO=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['fields']['x-amz-algorithm'])")
S3_CRED=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['fields']['x-amz-credential'])")
S3_DATE=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['fields']['x-amz-date'])")
S3_TOKEN=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['fields']['x-amz-security-token'])")
S3_POLICY=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['fields']['policy'])")
S3_SIG=$(echo "$RESP" | python3 -c "import sys,json; print(json.load(sys.stdin)['fields']['presigned_url']['fields']['x-amz-signature'])")

echo "  key = $S3_KEY"
echo "📤 S3'e yükleniyor: $FILE"
UPLOAD_RESP=$(curl -s -X POST "$S3_URL" \
  -F "key=$S3_KEY" \
  -F "x-amz-algorithm=$S3_ALGO" \
  -F "x-amz-credential=$S3_CRED" \
  -F "x-amz-date=$S3_DATE" \
  -F "x-amz-security-token=$S3_TOKEN" \
  -F "policy=$S3_POLICY" \
  -F "x-amz-signature=$S3_SIG" \
  -F "file=@$FILE" \
  -w "\nHTTP:%{http_code}")

echo "$UPLOAD_RESP"
echo ""
echo "📌 Yüklenen key: $S3_KEY"
