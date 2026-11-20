#!/data/data/com.termux/files/usr/bin/bash

USERNAME="${1:-darkgothnox}"
PASSWORD="${2:-asddsa03}"
EMAIL="${3:-dldldlslsl@3.dw}"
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
    # Temel sıralar
    ("username|o|password", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|"),
    ("username|o|password|email_raw", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|{e}|"),
    ("username|o|password|email_enc", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|{ee}|"),
    ("username|o|password|device_id", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|{d}|"),
    ("username|o|password|email_raw|device_id", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|{e}|{d}|"),
    ("username|o|password|email_enc|device_id", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|{ee}|{d}|"),
    ("username|o|password|device_id|email_raw", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|{d}|{e}|"),
    ("username|o|password|device_id|email_enc", lambda u,o,p,e,d,ee: f"{u}|{o}|{p}|{d}|{ee}|"),
    # Email başta
    ("email_raw|username|o|password", lambda u,o,p,e,d,ee: f"{e}|{u}|{o}|{p}|"),
    ("email_enc|username|o|password", lambda u,o,p,e,d,ee: f"{ee}|{u}|{o}|{p}|"),
    ("email_raw|username|o|password|device_id", lambda u,o,p,e,d,ee: f"{e}|{u}|{o}|{p}|{d}|"),
    # Device başta
    ("device_id|username|o|password", lambda u,o,p,e,d,ee: f"{d}|{u}|{o}|{p}|"),
    ("device_id|username|o|password|email_raw", lambda u,o,p,e,d,ee: f"{d}|{u}|{o}|{p}|{e}|"),
    # Farklı sıralar
    ("username|email_raw|o|password", lambda u,o,p,e,d,ee: f"{u}|{e}|{o}|{p}|"),
    ("username|email_enc|o|password", lambda u,o,p,e,d,ee: f"{u}|{ee}|{o}|{p}|"),
    ("username|device_id|o|password", lambda u,o,p,e,d,ee: f"{u}|{d}|{o}|{p}|"),
    # Password başta
    ("password|username|o", lambda u,o,p,e,d,ee: f"{p}|{u}|{o}|"),
    # Sadece username|o
    ("username|o", lambda u,o,p,e,d,ee: f"{u}|{o}|"),
    # Sadece o
    ("o", lambda u,o,p,e,d,ee: f"{o}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(username, o, pw, email, device_id, email_enc)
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
    body = " | ".join(out[:-1])[:200]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {s!r}")
        break
PYEOF
