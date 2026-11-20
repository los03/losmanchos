#!/data/data/com.termux/files/usr/bin/bash
NICK=" {2:-asddsa03}"
UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

O= (python3 -c "
import sys; sys.path.insert(0,' NICK',' O'))
")

echo "o =  CK"
curl -s "https://api.c2me.cc/b/shuffle?nick= PASSWORD&o= CK" 
 -H "User-Agent: $UA" 
 -H 'Accept-Encoding: gzip' --compressed
