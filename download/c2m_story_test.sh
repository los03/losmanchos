#!/data/data/com.termux/files/usr/bin/bash
# presigned_send_story_android - checksum varyasyon testi

NICK="${1:-darkgothnox}"
PASSWORD="${2:-asddsa03}"
FILENAME="${3:-2141cec1fbe43b8bd951ba1cdc95d75b9f0a4db0eff71cf70606c7ea7a4e4953.jpg}"
INTEGRITY_TOKEN="${4:-Cp4CARCnMGvp3R8mTsJjDIhKC7k-aQTJQ_ckcwBL1R4_XCULfR0xV43F-AHD40gAxSBN0LBJc2hLmp_dO2WFo3zqtuOYylAOjYalAI-SDh236-4YHxBjr3gRFG-7Ulc4eynEQdkZXXKy6uE-zgU7sVn1zRA04E2vrVHGO9SR2gN2reMHoTDEINC3233ZK1PSs4ORuuJHcu3AcrD5h8PSJkJfWSBvD_AXQohrxWEIAYNLduu29yrCwxXfppostLdZA5qXHKZ_l1Z4nsZApbSpMx32Sf-nioeHOXyBL5EEjlpSnz8DTpgxGMbpuB3McjVCbjBi7zNOjoh7zgcZW8rCisLqmaLMFo6DTx3v2u8_0gJBfdMJEN48HHeT3B2NRjcIYRp-ATauf1S5O8ygfMHwv1i6OrEPj7U___8HouiItVdWlIdqXnlQYgGBgoNseS41KEwEzRRilmCorEF-pBJRhKbXVJITpd14LDzUNgAKz_NNxwLUxE_laRlglJpvOXZfHSmxariALCrLA7i79CzPGJTwpRE8Yz1v48EArmnRIYZq}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

BUILD='{"FINGERPRINT":"samsung/pa1qxtur/pa1q:17/CP2A.260605.016/S931BXXSDDZJ1_OXMDDZJ1:user/release-keys","MODEL":"SM-S931B","MANUFACTURER":"samsung","BRAND":"samsung","DEVICE":"pa1q","BOARD":"sun","HOST":"SWDK3004","PRODUCT":"pa1qxtur","BS_FOLDER":false}'
BUILD_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1], safe=''))" "$BUILD")

echo "=== presigned_send_story_android ==="
echo "nick:     $NICK"
echo "filename: $FILENAME"
echo ""

for variant in 1 2 3 4 5 6 7 8; do
    O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

    case $variant in
        1) S="$FILENAME|$NICK|$O|$PASSWORD|" ;;
        2) S="$NICK|$O|$PASSWORD|$FILENAME|" ;;
        3) S="$NICK|$O|$PASSWORD|" ;;
        4) S="$FILENAME|$NICK|$O|$PASSWORD|$INTEGRITY_TOKEN|" ;;
        5) S="$NICK|$O|$PASSWORD|$INTEGRITY_TOKEN|" ;;
        6) S="$NICK|$INTEGRITY_TOKEN|$O|$PASSWORD|" ;;
        7) S="$INTEGRITY_TOKEN|$NICK|$O|$PASSWORD|" ;;
        8) S="$FILENAME|$NICK|$O|$PASSWORD|$BUILD|" ;;
    esac

    CK=$(python3 -c "
import sys
s = sys.argv[1]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$S")

    echo "=== Varyasyon $variant: $S ==="

    RESP=$(curl -s --http2 -X POST "https://api.c2me.cc/b/presigned_send_story_android?nick=$NICK&integrity_token=$INTEGRITY_TOKEN&password=$PASSWORD&filename=$FILENAME&hasEditing=false&build=$BUILD_ENC&source=camera&type=photo&o=$O&checksum=$CK" \
        -H "User-Agent: $UA" \
        -H 'content-length: 0' \
        -H 'Accept-Encoding: gzip' --compressed \
        -w "\nHTTP: %{http_code}")

    CODE=$(echo "$RESP" | tail -1 | cut -d: -f2)
    BODY=$(echo "$RESP" | head -n -1)

    if echo "$BODY" | grep -q '"status": "OK"'; then
        echo "✅✅✅ BAŞARILI: $BODY"
        echo "🎯 ÇALIŞAN: S = $S"
        exit 0
    else
        echo "❌ HTTP $CODE: $(echo "$BODY" | head -c 100)"
    fi
    echo ""
    sleep 2
done

echo "❌ Hiçbiri çalışmadı (integrity_token eski olabilir)"
