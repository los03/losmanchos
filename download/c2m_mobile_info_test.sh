#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-anon-47f7ce177fd9372}"
PASSWORD="${2:-ehkg702c7lng0fmtjbtp9c122n1vot0ba6771obd}"
TOKEN="${3:-cxkjzgaESu6ygYMRFAU4Kk:APA91bHt5_18MuMqVVKIRPVKN4UMee2yAGAT_-73P35wgYM9XKVPfjlERUlYznw8x_nIjKviG5WZrL5H759inuN-aw4VNCR3U5jC-npFjMPfrLaU0tN52-g}"
DEVICE_ID="${4:-c6a0debb1401cedf}"
PHONE_TYPE="${5:-a}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$TOKEN" "$DEVICE_ID" "$PHONE_TYPE" << 'PYEOF'
import sys, random, string, subprocess, urllib.parse

nick, pw, token, device_id, phone_type = sys.argv[1:6]
token_enc = urllib.parse.quote(token, safe='')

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
    ("nick|o|password", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|"),
    ("nick|o|password|token", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|{t}|"),
    ("nick|o|password|token|phoneType|device_id", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|{t}|{pt}|{d}|"),
    ("nick|o|password|device_id|phoneType|token", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|{d}|{pt}|{t}|"),
    ("nick|o|password|phoneType|device_id|token", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|{pt}|{d}|{t}|"),
    ("token|nick|o|password", lambda n,o,p,t,d,pt: f"{t}|{n}|{o}|{p}|"),
    ("nick|o|password|token|device_id", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|{t}|{d}|"),
    ("nick|o|password|device_id|token", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|{d}|{t}|"),
    ("nick|o|password|token_enc", lambda n,o,p,t,d,pt: f"{n}|{o}|{p}|{urllib.parse.quote(t, safe='')}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, token, device_id, phone_type)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/mobile_info?nick={nick}&password={pw}&phoneType={phone_type}&device_id={device_id}&checksum={ck}&token={token_enc}&o={o}"
    r = subprocess.run([
        "curl", "-s", "--http2", "-L", "-X", "GET", url,
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Encoding: gzip",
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
