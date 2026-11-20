#!/data/data/com.termux/files/usr/bin/bash

USERNAME="${1:-testuser12345}"
PASSWORD="${2:-asddsa03}"
EMAIL="${3:-test@test.com}"
DEVICE_ID="${4:-c6a0debb1401cedf}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$USERNAME" "$PASSWORD" "$EMAIL" "$DEVICE_ID" << 'PYEOF'
import sys, random, string, subprocess, urllib.parse

username, pw, email, device_id = sys.argv[1:5]
email_enc = urllib.parse.quote(email, safe='')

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
    ("device_id|username|o|password|email", lambda u,o,p,e,d: f"{d}|{u}|{o}|{p}|{e}|"),
    ("password|username|o", lambda u,o,p,e,d: f"{p}|{u}|{o}|"),
    ("username|o", lambda u,o,p,e,d: f"{u}|{o}|"),
    ("o", lambda u,o,p,e,d: f"{o}|"),
    ("email", lambda u,o,p,e,d: f"{e}|"),
    ("username", lambda u,o,p,e,d: f"{u}|"),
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
    body = " | ".join(out[:-1])[:150]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {s!r}")
        break
PYEOF
