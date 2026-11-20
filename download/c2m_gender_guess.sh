#!/data/data/com.termux/files/usr/bin/bash

# Kullanım: ~/c2m_gender_guess.sh <nick> <password>
# Shuffle listesindeki kullanıcıların cinsiyetini bio ve tag'lerden tahmin eder

NICK="${1:-48328}"
PASSWORD="${2:-asddsa03}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

O=$(python3 -c "import random,string; print(''.join(random.choices(string.ascii_letters+string.digits,k=32)))")
CHECKSUM=$(python3 -c "
import sys
nick, o, pw = sys.argv[1:4]
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = nick + '|' + o + '|' + pw + '|'
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
print(str(h))
" "$NICK" "$O" "$PASSWORD")

curl -s "https://api.c2me.cc/b/shuffle?nick=$NICK&password=$PASSWORD&o=$O&checksum=$CHECKSUM" \
  -H "User-Agent: $UA" \
  -H 'Accept-Encoding: gzip' --compressed | \
python3 -c "
import sys, json
data = json.load(sys.stdin)
users = data.get('online_users', [])
for u in users[:20]:
    nick = u.get('nick', '')
    bio = (u.get('bio') or '').lower()
    tags = ' '.join(u.get('tags') or []).lower()
    text = bio + ' ' + tags
    if any(k in text for k in ['erkek', 'adam', 'bay', 'male', 'gay']):
        gender = '👨 Erkek'
    elif any(k in text for k in ['kız', 'kadın', 'bayan', 'female', 'kadin']):
        gender = '👩 Kadın'
    else:
        gender = '❓ Bilinmiyor'
    print(f'{nick:30} {gender:15} | {bio[:40]} | tags: {tags[:30]}')
"
