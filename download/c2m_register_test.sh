#!/data/data/com.termux/files/usr/bin/bash

# Kullanım: ~/c2m_register_test.sh [username] [password] [email] [device_id]
USERNAME="${1:-$(python3 -c 'import random,string; print("".join(random.choices(string.ascii_lowercase+string.digits,k=10)))')}"
PASSWORD="${2:-asddsa03}"
EMAIL="${3:-$(python3 -c 'import random,string; print("".join(random.choices(string.ascii_lowercase+string.digits,k=8))+"@test.com")')}"
DEVICE_ID="${4:-$(python3 -c 'import random,string; print("".join(random.choices("0123456789abcdef",k=16)))')}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

echo "username  = $USERNAME"
echo "password  = $PASSWORD"
echo "email     = $EMAIL"
echo "device_id = $DEVICE_ID"
echo ""

EMAIL_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$EMAIL")

python3 - "$USERNAME" "$PASSWORD" "$EMAIL" "$DEVICE_ID" "$EMAIL_ENC" << 'PYEOF'
import sys, random, string, subprocess, urllib.parse

username, pw, email, device_id, email_enc = sys.argv[1:6]

A = 0x1003F
OFF = 0x93
M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'

def cksum(s):
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters+string.digits, k=32))

UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

variants = [
    ("username|o|password", lambda u,o,p,e,d: f"{u}|{o}|{p}|"),
    ("username|o|password|email", lambda u,o,p,e,d: f"{u}|{o}|{p}|{e}|"),
    ("username|o|password|device_id", lambda u,o,p,e,d: f"{u}|{o}|{p}|{d}|"),
    ("username|o|password|email|device_id", lambda u,o,p,e,d: f"{u}|{o}|{p}|{e}|{d}|"),
    ("username|o|password|device_id|email", lambda u,o,p,e,d: f"{u}|{o}|{p}|{d}|{e}|"),
    ("email|username|o|password", lambda u,o,p,e,d: f"{e}|{u}|{o}|{p}|"),
    ("username|email|o|password", lambda u,o,p,e,d: f"{u}|{e}|{o}|{p}|"),
    ("device_id|username|o|password", lambda u,o,p,e,d: f"{d}|{u}|{o}|{p}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(username, o, pw, email, device_id)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/register?password={pw}&device_id={device_id}&checksum={ck}&email={email_enc}&username={username}&o={o}"
    r = subprocess.run([
        "curl", "-s", "--http2", "-L", "-X", "POST", url,
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Encoding: gzip",
        "-H", "content-length: 0",
        "--compressed",
        "-w", "\nHTTP:%{http_code}"
    ], capture_output=True, text=True)
    out = r.stdout.strip().split("\n")
    code = out[-1].replace("HTTP:", "")
    body = " | ".join(out[:-1])[:120]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {s!r}")
        print(f"   -> kullanıcı: {username}")
        break
PYEOF
