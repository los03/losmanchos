#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-anon-0e776ae89d43a39}"
MESSAGE_TYPE="${2:-text}"
TYPE="${3:-auto}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$MESSAGE_TYPE" "$TYPE" << 'PYEOF'
import sys, random, string, subprocess

nick, message_type, type_val = sys.argv[1:4]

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
    ("nick|o|password", lambda n,o,mt,t: f"{n}|{o}|"),
    ("nick|o|message_type|type", lambda n,o,mt,t: f"{n}|{o}|{mt}|{t}|"),
    ("nick|o|type|message_type", lambda n,o,mt,t: f"{n}|{o}|{t}|{mt}|"),
    ("message_type|nick|o", lambda n,o,mt,t: f"{mt}|{n}|{o}|"),
    ("nick|o|message_type", lambda n,o,mt,t: f"{n}|{o}|{mt}|"),
    ("nick|o|type", lambda n,o,mt,t: f"{n}|{o}|{t}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, message_type, type_val)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/add_message_resend_event?nick={nick}&message_type={message_type}&type={type_val}&o={o}&checksum={ck}"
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
