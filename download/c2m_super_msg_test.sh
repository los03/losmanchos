#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-darkgothnox}"
PASSWORD="${2:-asddsa03}"
TO_NICK="${3:-1axksamustukadini}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$TO_NICK" << 'PYEOF'
import sys, random, string, subprocess

nick, pw, to_nick = sys.argv[1:4]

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
    ("nick|o|password", lambda n,o,p,t: f"{n}|{o}|{p}|"),
    ("nick|o|password|to_nick", lambda n,o,p,t: f"{n}|{o}|{p}|{t}|"),
    ("to_nick|nick|o|password", lambda n,o,p,t: f"{t}|{n}|{o}|{p}|"),
    ("nick|to_nick|o|password", lambda n,o,p,t: f"{n}|{t}|{o}|{p}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, to_nick)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/send_super_message?to_nick={to_nick}&nick={nick}&password={pw}&o={o}&checksum={ck}"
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
