#!/data/data/com.termux/files/usr/bin/bash

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
BASE="https://api.c2me.cc"

echo "=== GET / (CORS testi) ==="
curl -s -i --http2 -X GET \
  "${BASE}/?$(date +%s%N)" \
  -H "Origin: https://evil.com" \
  -H "User-Agent: ${UA}" \
  | grep -iE "access-control|vary|^HTTP"

echo ""
echo "=== GET / (Origin olmadan) ==="
curl -s -i --http2 -X GET \
  "${BASE}/?$(date +%s%N)" \
  -H "User-Agent: ${UA}" \
  | grep -iE "access-control|^HTTP"

echo ""
echo "=== POST /b/add_message_resend_event (CORS testi) ==="
O=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=32)))')
CK=$(python3 -c "
s='${O}|'
A=0x1003F; OFF=0x93; M=(1<<60)-1
sb='15CSD8J1B15A41MAS7D10UPM3G1T5'
h=0x1865
for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
print(h)
")
curl -s -i --http2 -X POST \
  "${BASE}/b/add_message_resend_event?nick=test&message_type=text&type=auto&o=${O}&checksum=${CK}" \
  -H "Origin: https://evil.com" \
  -H "User-Agent: ${UA}" \
  | grep -iE "access-control|vary|^HTTP"
