#!/data/data/com.termux/files/usr/bin/bash

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
BASE="https://api.c2me.cc"
S="bipolar"

cksum() { python3 -c "
import sys
s=sys.argv[1]; A=0x1003F; OFF=0x93; M=(1<<60)-1
sb='15CSD8J1B15A41MAS7D10UPM3G1T5'
h=0x1865
for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
print(h)
" "$1"; }

# Test 1: o|s| (bizim bulduğumuz)
echo "=== Test 1: o|s| formatı ==="
O=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=32)))')
CK=$(cksum "${O}|${S}|")
echo "o=$O"
echo "checksum=$CK"
curl -s -o /dev/null -w "  o|s|: %{http_code}|%{size_download}\n" --http2 \
  "${BASE}/b/search?s=${S}&o=${O}&checksum=${CK}" -H "User-Agent: ${UA}"
sleep 1

# Test 2: o| (script'in kullandığı)
echo "=== Test 2: o| formatı ==="
O=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=32)))')
CK=$(cksum "${O}|")
echo "o=$O"
curl -s -o /dev/null -w "  o|: %{http_code}|%{size_download}\n" --http2 \
  "${BASE}/b/search?s=${S}&o=${O}&checksum=${CK}" -H "User-Agent: ${UA}"
sleep 1

# Test 3: s|o| (önceki deneme)
echo "=== Test 3: s|o| formatı ==="
O=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=32)))')
CK=$(cksum "${S}|${O}|")
curl -s -o /dev/null -w "  s|o|: %{http_code}|%{size_download}\n" --http2 \
  "${BASE}/b/search?s=${S}&o=${O}&checksum=${CK}" -H "User-Agent: ${UA}"
sleep 1

# Test 4: o = timestamp + random
echo "=== Test 4: o = timestamp + random ==="
TS=$(date +%s)
RAND=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=20)))')
O="${TS}${RAND}"
CK=$(cksum "${O}|${S}|")
echo "o=$O"
curl -s -o /dev/null -w "  ts: %{http_code}|%{size_download}\n" --http2 \
  "${BASE}/b/search?s=${S}&o=${O}&checksum=${CK}" -H "User-Agent: ${UA}"
sleep 1

# Test 5: o = timestamp (sadece)
echo "=== Test 5: o = timestamp (sadece) ==="
O=$(date +%s)
CK=$(cksum "${O}|${S}|")
echo "o=$O"
curl -s -o /dev/null -w "  ts-only: %{http_code}|%{size_download}\n" --http2 \
  "${BASE}/b/search?s=${S}&o=${O}&checksum=${CK}" -H "User-Agent: ${UA}"
sleep 1

# Test 6: o|s| 3 kez tekrar (tutarlılık)
echo "=== Test 6: o|s| 3 tekrar ==="
for i in 1 2 3; do
  O=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=32)))')
  CK=$(cksum "${O}|${S}|")
  C=$(curl -s -o /dev/null -w "%{http_code}" --http2 \
    "${BASE}/b/search?s=${S}&o=${O}&checksum=${CK}" -H "User-Agent: ${UA}")
  echo "  deneme $i: $C"
  sleep 1
done
