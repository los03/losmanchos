#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-4838282113}"
PASSWORD="${2:-asddsa03}"
FILENAME="${3:-42d71db1cfa9fefd56c0c7002e0d95149e772bdbebbe2860578a01fe2a9646a4.jpg}"
EXT=".${FILENAME##*.}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$FILENAME" "$EXT" << 'PYEOF'
import sys, random, string, subprocess

nick, pw, filename, ext = sys.argv[1:5]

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
    ("filename|nick|o|password", lambda n,o,p,f,e: f"{f}|{n}|{o}|{p}|"),
    ("nick|o|password|filename", lambda n,o,p,f,e: f"{n}|{o}|{p}|{f}|"),
    ("nick|o|password", lambda n,o,p,f,e: f"{n}|{o}|{p}|"),
    ("nick|o|password|extension", lambda n,o,p,f,e: f"{n}|{o}|{p}|{e}|"),
    ("extension|nick|o|password", lambda n,o,p,f,e: f"{e}|{n}|{o}|{p}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, filename, ext)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/presigned_upload_user_picture?filename={filename}&nick={nick}&password={pw}&o={o}&checksum={ck}"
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
