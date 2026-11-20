#!/data/data/com.termux/files/usr/bin/bash
NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"
UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

gen_o() { python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))"; }
gen_ck() { python3 -c "import sys; sys.path.insert(0,'$HOME'); from checksum import checksum; print(checksum('$1','$2','$3'))"; }

t() {
    local name="$1" url="$2"
    echo ""
    echo "=== $name ==="
    echo "URL: $url"
    curl -s -o /dev/null -w "HTTP: %{http_code}\n" "$url" -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed
}

# @RequiresAuthentication OLANLAR (checksum gerekir)
O=$(gen_o); CK=$(gen_ck "$NICK" "$PASSWORD" "$O")
t "shuffle" "https://api.c2me.cc/b/shuffle?nick=$NICK&password=$PASSWORD&o=$O&checksum=$CK"
t "shuffleFilter" "https://api.c2me.cc/b/shuffleFilter?nick=$NICK&password=$PASSWORD&o=$O&checksum=$CK"
t "promote_remaining" "https://api.c2me.cc/b/promote_remaining?nick=$NICK&password=$PASSWORD&o=$O&checksum=$CK"
t "block_list" "https://api.c2me.cc/b/block_list?nick=$NICK&password=$PASSWORD&o=$O&checksum=$CK"

# @RequiresAuthentication OLMAYANLAR (checksum gerekmez)
t "nick_available" "https://api.c2me.cc/b/nick_available?nick_to_check=test123"
t "get_filter_cities" "https://api.c2me.cc/b/get_filter_cities?country_code=TR"
t "get_filter_countries" "https://api.c2me.cc/b/get_filter_countries?locale=tr"
