#!/data/data/com.termux/files/usr/bin/bash

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
NICK="test"
PW="test"
TARGET="8egy"
O=$(python3 -c 'import random,string;print("".join(random.choices(string.ascii_letters+string.digits,k=32)))')

echo "================================================================"
echo " Test 3: Checksum format varyantları"
echo " o=${O}"
echo "================================================================"

# Format listesi
declare -a FORMATS=(
  "nick|o|pw|:${NICK}|${O}|${PW}|"
  "nick|o|pw|u|:${NICK}|${O}|${PW}|${TARGET}|"
  "nick|o|pw|target|:${NICK}|${O}|${PW}|${TARGET}|"
  "u|nick|o|pw|:${TARGET}|${NICK}|${O}|${PW}|"
  "nick|u|o|pw|:${NICK}|${TARGET}|${O}|${PW}|"
  "o|nick|pw|:${O}|${NICK}|${PW}|"
)

for ENTRY in "${FORMATS[@]}"; do
  NAME="${ENTRY%%:*}"
  PAYLOAD="${ENTRY#*:}"
  
  CK=$(python3 -c "
s='${PAYLOAD}'
A=0x1003F; OFF=0x93; M=(1<<60)-1
sb='15CSD8J1B15A41MAS7D10UPM3G1T5'
h=0x1865
for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
print(h)
")
  
  code=$(curl -s -o /dev/null -w "%{http_code}|%{size_download}" --http2 --max-time 10 \
    "https://api.c2me.cc/b/get_bio_with_idle?enabled_check=1&u=${TARGET}&nick=${NICK}&password=${PW}&o=${O}&checksum=${CK}" \
    -H "User-Agent: ${UA}")
  printf '%-25s %s\n' "$NAME" "$code"
  sleep 0.5
done
