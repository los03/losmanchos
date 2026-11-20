#!/data/data/com.termux/files/usr/bin/bash

IP="35.178.43.250"
PORT="8080"
BASE="http://${IP}:${PORT}"
UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

echo "================================================================"
echo " Test 1: voice_call_service_url erişim kontrolü"
echo " Hedef: ${BASE}"
echo "================================================================"

for P in / /health /status /admin /swagger.json /api-docs /openapi.json /metrics /version; do
  echo "--- GET ${P} ---"
  curl -s -i --max-time 5 "${BASE}${P}" -H "User-Agent: ${UA}" 2>&1 | head -15
  echo ""
  sleep 0.5
done
