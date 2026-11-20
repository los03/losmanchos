#!/data/data/com.termux/files/usr/bin/bash

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
O=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=32)))')
CK=$(python3 -c "
s='${O}|'
A=0x1003F; OFF=0x93; M=(1<<60)-1
sb='15CSD8J1B15A41MAS7D10UPM3G1T5'
h=0x1865
for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
print(h)
")

echo "================================================================"
echo " Test 4: features app varyantları"
echo " o=${O}"
echo "================================================================"

for APP in android ios web admin internal test staging; do
  echo "--- app=${APP} ---"
  n=$(curl -s --http2 --max-time 10 \
    "https://api.c2me.cc/b/features?app=${APP}&device_id=test&o=${O}&checksum=${CK}" \
    -H "User-Agent: ${UA}" \
    | python3 -c "import sys,json;d=json.load(sys.stdin);print('keys:',len(d),'| first_keys:',list(d.keys())[:5])" 2>/dev/null || echo "PARSE_ERR")
  echo "$n"
  sleep 0.5
done

echo ""
echo "--- Tam JSON (android) ---"
curl -s --http2 --max-time 10 \
  "https://api.c2me.cc/b/features?app=android&device_id=test&o=${O}&checksum=${CK}" \
  -H "User-Agent: ${UA}" \
  | python3 -m json.tool 2>/dev/null | head -60
