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
    ("nick|o|password|idle", lambda n,o,p: f"{n}|{o}|{p}|idle|"),
    ("nick|o|password|bio", lambda n,o,p: f"{n}|{o}|{p}|bio|"),
    ("nick|o|password|with_idle", lambda n,o,p: f"{n}|{o}|{p}|with_idle|"),
    ("nick|o|password|get_me_bio_with_idle", lambda n,o,p: f"{n}|{o}|{p}|get_me_bio_with_idle|"),
    ("get_me_bio_with_idle|nick|o|password", lambda n,o,p: f"get_me_bio_with_idle|{n}|{o}|{p}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/get_me_bio_with_idle?nick={nick}&password={pw}&o={o}&checksum={ck}"
    r = subprocess.run([
        "curl", "-s", "--http2", "-L", "-X", "GET", url,
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Encoding: gzip",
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
