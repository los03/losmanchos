#!/data/data/com.termux/files/usr/bin/bash
NICK="${1:-RabidSaint}"
PASSWORD="${2:-asddsa03}"

O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")

CHECKSUM=$(python3 -c "
import sys
sys.path.insert(0,'$HOME')
from checksum import checksum
print(checksum('$NICK','$PASSWORD','$O'))
")

echo "o        = $O"
echo "checksum = $CHECKSUM"

curl -s "https://api.c2me.cc/b/shuffle?nick=$NICK&password=$PASSWORD&o=$O&checksum=$CHECKSUM" \
  -H 'User-Agent: Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)' \
  -H 'Accept-Encoding: gzip' --compressed
