#!/data/data/com.termux/files/usr/bin/bash
NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"
UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

gen_o() {
    python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))"
}

gen_checksum() {
    python3 -c "
import sys
sys.path.insert(0,'$HOME')
from checksum import checksum
print(checksum('$1','$2','$3'))
"
}

test_endpoint() {
    local name="$1"
    local path="$2"
    local extra="$3"
    local o=$(gen_o)
    local ck=$(gen_checksum "$NICK" "$PASSWORD" "$o")
    
    local url="https://api.c2me.cc${path}?${extra}nick=${NICK}&password=${PASSWORD}&o=${o}&checksum=${ck}"
    # Eğer extra boşsa, başında ? olmasın
    if [ -z "$extra" ]; then
        url="https://api.c2me.cc${path}?nick=${NICK}&password=${PASSWORD}&o=${o}&checksum=${ck}"
    fi
    
    echo ""
    echo "=== $name ==="
    echo "URL: $url"
    local resp=$(curl -s -o /tmp/resp.txt -w "%{http_code}" "$url" -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed)
    echo "HTTP: $resp"
    head -c 300 /tmp/resp.txt
    echo ""
}

# Test edilecek endpoint'ler (extra parametrelerle)
test_endpoint "search_sarcasm" "/b/search" "s=%23sarcasm&"
test_endpoint "shuffle" "/b/shuffle" ""
test_endpoint "getFilterCities" "/b/getFilterCities" ""
test_endpoint "nickAvailable" "/b/nickAvailable" "nick_to_check=test123&"
test_endpoint "promoteRemaining" "/b/promoteRemaining" ""
