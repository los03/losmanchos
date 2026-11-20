#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-4838282113}"
PASSWORD="${2:-asddsa03}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" << 'PYEOF'
import sys, random, string, subprocess

nick, pw = sys.argv[1:3]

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
    ("nick|o|password", lambda n,o,p: f"{n}|{o}|{p}|"),
    ("nick|o|password|video_call", lambda n,o,p: f"{n}|{o}|{p}|video_call|"),
    ("video_call|nick|o|password", lambda n,o,p: f"video_call|{n}|{o}|{p}|"),
    ("nick|o|password|video_call_credential", lambda n,o,p: f"{n}|{o}|{p}|video_call_credential|"),
    ("video_call_credential|nick|o|password", lambda n,o,p: f"video_call_credential|{n}|{o}|{p}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/video_call_credential?nick={nick}&password={pw}&o={o}&checksum={ck}"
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
