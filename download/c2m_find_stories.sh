#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-48328}"
PW="${2:-asddsa03}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

# Shuffle çek
O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")
CK=$(python3 -c "
import sys
nick, o, pw = sys.argv[1:4]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = nick + '|' + o + '|' + pw + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$NICK" "$O" "$PW")

curl -s "https://api.c2me.cc/b/shuffle?nick=$NICK&password=$PW&o=$O&checksum=$CK" \
  -H "User-Agent: $UA" -H 'Accept-Encoding: gzip' --compressed | \
python3 -c "
import sys, json
data = json.load(sys.stdin)

# online_users içindeki story'ler
print('=== online_users ===')
for u in data.get('online_users', []):
    for s in u.get('stories', []):
        print(f\"{u['nick']}|{s['story_id']}|{s['type']}\")

# ayrı stories listesi
print('=== stories ===')
for u in data.get('stories', []):
    for s in u.get('stories', []):
        print(f\"{u['nick']}|{s['story_id']}|{s['type']}\")
"
