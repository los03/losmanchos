#!/data/data/com.termux/files/usr/bin/bash

S="${1:-bipolar}"
BASE="https://api.c2me.cc"
UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
SLEEP=0.5
TS=$(date +%s)

# Path varyantları
for P in \
  "/b/search" "/search" "/api/search" "/v1/search" "/v2/search" \
  "/b/user/search" "/b/users/search" "/b/search/user" \
  "/b/find" "/b/find/user" "/b/query" \
  "/search/b" "/b/users" "/b/user" ; do
  code=$(curl -s -o /dev/null -w "%{http_code}|%{size_download}" --http2 \
    "${BASE}${P}?s=${S}&_=${TS}" -H "User-Agent: $UA")
  printf '%-25s %s\n' "$P" "$code"
  sleep $SLEEP
done

echo
echo "--- Metot testi /b/search ---"
for M in GET POST PUT PATCH DELETE; do
  code=$(curl -s -o /dev/null -w "%{http_code}|%{size_download}" --http2 \
    -X "$M" "${BASE}/b/search?_=${TS}" \
    -H "User-Agent: $UA" \
    -H "Content-Type: application/json" \
    -d '{"s":"bipolar"}')
  printf '%-25s %s\n' "$M /b/search" "$code"
  sleep $SLEEP
done
